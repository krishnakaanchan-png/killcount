from __future__ import annotations

import difflib
import json
import os
import re
import secrets
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .cases import freeze, load_project
from .exports import foundry_result, markdown, pilot_summary, sarif
from .store import Store


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartInput(InputModel):
    project_path: str | None = Field(default=None, max_length=500)
    module: str | None = Field(default=None, max_length=80)
    source: str = Field(default="", max_length=250_000)
    suite: str = Field(default="", max_length=250_000)
    budget: int = Field(default=6, ge=1, le=20)


class SuiteInput(InputModel):
    source: str = Field(max_length=250_000)


class ReviewInput(InputModel):
    finding_id: str = Field(max_length=250)
    reviewer: str = Field(min_length=1, max_length=120)
    decision: Literal["accepted", "dismissed", "needs_changes"]
    comment: str = Field(min_length=1, max_length=4000)
    review_seconds: float | None = Field(default=None, ge=0, le=86400)


def _authenticate_evaluator(request: Request):
    authorization = request.headers.get("authorization", "")
    token = authorization.removeprefix("Bearer ") if authorization.startswith("Bearer ") else ""
    shared = os.getenv("TESTGUARD_EVALUATOR_TOKEN")
    if shared:
        if len(shared) < 32:
            raise HTTPException(503, "Evaluator development token must contain at least 32 characters")
        if not secrets.compare_digest(shared, token):
            raise HTTPException(401, "Evaluator authentication required")
        return
    tenant = os.getenv("TESTGUARD_ENTRA_TENANT_ID", "")
    audience = os.getenv("TESTGUARD_ENTRA_AUDIENCE", "")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", tenant) or not audience:
        raise HTTPException(503, "Configure Microsoft Entra evaluator authentication before exposing this endpoint")
    if not token:
        raise HTTPException(401, "Bearer token required")
    try:
        keys = jwt.PyJWKClient(f"https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys", cache_keys=True)
        key = keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(token, key.key, algorithms=["RS256"], audience=audience,
                            issuer=f"https://login.microsoftonline.com/{tenant}/v2.0",
                            options={"require": ["exp", "iss", "aud"]})
    except jwt.PyJWTError as error:
        raise HTTPException(401, "Invalid evaluator identity") from error
    if "TestGuard.Evaluate" not in claims.get("roles", []):
        raise HTTPException(403, "TestGuard.Evaluate application role required")


def _add_evaluators(app: FastAPI, store: Store):
    @app.post("/evaluators/{metric}")
    def evaluate_metric(metric: Literal["fault_detection", "approved_change_acceptance", "policy"],
                        payload: dict, request: Request):
        _authenticate_evaluator(request)
        try:
            item = payload["data"]["item"]
            report = store.report(item["run_id"])
            if item.get("suite_hash") != report["suite_hash"] or item.get("case_hash") != report["case_hash"]:
                raise ValueError("Evaluator input must bind to the finalized suite and frozen case hashes")
            return foundry_result(report, metric)
        except (ValueError, KeyError) as error:
            raise HTTPException(400, str(error)) from error


def evaluator_application() -> FastAPI:
    app = FastAPI(title="TestGuard Foundry Evaluator", docs_url=None, redoc_url=None)
    if os.getenv("TESTGUARD_STORAGE_ACCOUNT_URL"):
        from .cloud import AzureEvidenceReader
        store = AzureEvidenceReader()
    else:
        store = Store(os.getenv("TESTGUARD_STORE", ".testguard"))
    _add_evaluators(app, store)

    @app.get("/health")
    def health():
        return {"status": "ready", "mode": "finalized-evidence-only"}

    return app


def create_app(store: Store | None = None, workspace: Path | None = None) -> FastAPI:
    store = store or Store(os.getenv("TESTGUARD_STORE", ".testguard"))
    root = (workspace or Path.cwd()).resolve()
    web = Path(__file__).with_name("web")
    app = FastAPI(title="TestGuard Review", docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    csrf_token = secrets.token_urlsafe(32)

    @app.middleware("http")
    async def protect_local_api(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc != request.headers.get("host"):
                return JSONResponse({"detail": "Cross-origin writes are not permitted"}, status_code=403)
            if not secrets.compare_digest(request.headers.get("x-testguard-token", ""), csrf_token):
                return JSONResponse({"detail": "Local session token required"}, status_code=403)
            if int(request.headers.get("content-length", "0")) > 600_000:
                return JSONResponse({"detail": "Request is too large"}, status_code=413)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid_input(request: Request, error: ValueError):
        return JSONResponse({"detail": str(error)}, status_code=400)

    @app.get("/api/session")
    def session():
        from .azure import AzureConfig
        try:
            config = AzureConfig.from_env()
            azure = {"configured": True, "deployment": config.deployment}
        except ValueError:
            azure = {"configured": False}
        return {"csrf_token": csrf_token, "azure": azure, "runner": store.runner.identity,
                "mcp": "configured", "telemetry": os.getenv("TESTGUARD_ENABLE_TELEMETRY") == "1"}

    @app.get("/api/runs")
    def runs():
        return store.list_runs()

    @app.post("/api/runs", status_code=201)
    def start(data: StartInput):
        if data.project_path:
            path = (root / data.project_path).resolve()
            if not path.is_relative_to(root) or path.suffix != ".json":
                raise ValueError("Choose a project JSON inside the workspace")
            case, initial = load_project(path, root)
        else:
            if not data.module or not data.source:
                raise ValueError("A project JSON or a module name and Python source are required")
            case, initial = freeze(data.module, data.source, max_mutants=100), ""
        return store.start(case, data.suite or initial, budget=data.budget, label="Review workspace")

    @app.get("/api/runs/{run_id}")
    def detail(run_id: str):
        _, metadata = store.load(run_id)
        directory = store.directory(run_id)
        report = store.report(run_id) if (directory / "latest.json").exists() or (directory / "report.json").exists() else None
        reviews = json.loads((directory / "reviews.json").read_text(encoding="utf-8")) if (directory / "reviews.json").exists() else []
        return {"metadata": metadata, "report": report, "reviews": reviews}

    @app.get("/api/runs/{run_id}/sources")
    def sources(run_id: str):
        case, metadata = store.load(run_id)
        directory = store.directory(run_id)
        if metadata["state"] in {"locked", "final"}:
            filename = "final-suite.py"
        elif metadata["submissions"]:
            filename = f"suite-{metadata['submissions']}.py"
        else:
            filename = "initial.py"
        candidate = (directory / filename).read_text(encoding="utf-8")
        initial = (directory / "initial.py").read_text(encoding="utf-8")
        return {"original": case.source, "candidate": candidate,
                "diff": "\n".join(difflib.unified_diff(initial.splitlines(), candidate.splitlines(), fromfile="initial.py", tofile="candidate.py", lineterm="")),
                "variants": [{"id": variant.id, "source": variant.source, "contract": variant.contract_suite}
                             for variant in case.variants if metadata["state"] == "final" or variant.partition == "feedback"]}

    @app.post("/api/runs/{run_id}/submit")
    def submit(run_id: str, data: SuiteInput):
        return store.submit(run_id, data.source)

    @app.post("/api/runs/{run_id}/finalize")
    def finalize(run_id: str, data: SuiteInput):
        return store.finalize(run_id, data.source)

    @app.post("/api/runs/{run_id}/reviews")
    def review(run_id: str, data: ReviewInput):
        return store.review(run_id, **data.model_dump())

    @app.get("/api/runs/{run_id}/events")
    def events(run_id: str):
        path = store.directory(run_id) / "events.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()][-200:]

    @app.get("/api/runs/{run_id}/export")
    def export(run_id: str, format: Literal["json", "markdown", "sarif", "suite"] = "json"):
        if format == "suite":
            text = sources(run_id)["candidate"]
            extension = "py"
        else:
            report = store.report(run_id)
            value = markdown(report) if format == "markdown" else sarif(report) if format == "sarif" else report
            text = value if isinstance(value, str) else json.dumps(value, indent=2)
            extension = {"markdown": "md", "json": "json", "sarif": "sarif"}[format]
        return Response(text, media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="testguard-{run_id}.{extension}"'})

    @app.get("/api/pilot")
    def pilot():
        return pilot_summary(store)

    @app.get("/")
    def index():
        return FileResponse(web / "index.html")

    if web.exists():
        app.mount("/static", StaticFiles(directory=web), name="static")
    return app