from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from .cases import digest, load_project
from .exports import markdown, pilot_csv, pilot_summary, sarif
from .runner import Runner
from .store import Store


ROOT = Path(__file__).resolve().parent.parent


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="TestGuard: executable evidence for AI-generated tests")
    root.add_argument("--store", type=Path, default=Path(os.getenv("TESTGUARD_STORE", ".testguard")))
    root.add_argument("--runner", choices=["docker", "local"], default="docker")
    root.add_argument("--allow-local", action="store_true", help="Explicitly permit unsandboxed execution of trusted code")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("sandbox-build", help="Build the Microsoft-based restricted runner")
    doctor = commands.add_parser("doctor", help="Inspect local prerequisites without sending source to a model")
    doctor.add_argument("--probe", action="store_true", help="Make a small authenticated Azure model request")
    for name in ("freeze", "evaluate", "generate"):
        command = commands.add_parser(name)
        command.add_argument("project", type=Path)
        command.add_argument("--budget", type=int, default=6)
        command.add_argument("--suite", type=Path)
        if name == "generate":
            command.add_argument("--arm", choices=["baseline", "control", "coverage", "mutation", "testguard"], default="testguard")
            command.add_argument("--allow-code-upload", action="store_true")
    for name in ("submit", "finalize"):
        command = commands.add_parser(name)
        command.add_argument("run_id")
        command.add_argument("--suite", type=Path, required=True)
    report = commands.add_parser("report")
    report.add_argument("run_id")
    report.add_argument("--format", choices=["json", "markdown", "sarif"], default="markdown")
    report.add_argument("--out", type=Path)
    check = commands.add_parser("check", help="Fail CI unless finalized evidence meets every policy dimension")
    check.add_argument("run_id")
    ci = commands.add_parser("ci", help="Evaluate and export evidence, failing if any policy dimension is unmet")
    ci.add_argument("project", type=Path)
    ci.add_argument("--suite", type=Path)
    ci.add_argument("--out", type=Path, default=Path(".build/testguard"))
    verify = commands.add_parser("verify")
    verify.add_argument("run_id")
    review = commands.add_parser("review")
    review.add_argument("run_id")
    review.add_argument("--finding", required=True)
    review.add_argument("--reviewer", required=True)
    review.add_argument("--decision", choices=["accepted", "dismissed", "needs_changes"], required=True)
    review.add_argument("--comment", required=True)
    review.add_argument("--seconds", type=float)
    pilot = commands.add_parser("pilot-report")
    pilot.add_argument("--csv", action="store_true")
    pilot.add_argument("--out", type=Path)
    benchmark = commands.add_parser("benchmark")
    benchmark.add_argument("manifest", type=Path)
    benchmark.add_argument("--repeats", type=int, default=3)
    benchmark.add_argument("--budget", type=int, default=6)
    benchmark.add_argument("--arms", nargs="+", choices=["baseline", "control", "coverage", "mutation", "testguard"])
    benchmark.add_argument("--deployments", nargs="+")
    benchmark.add_argument("--allow-code-upload", action="store_true")
    comparison = commands.add_parser("compare-suites", help="Compare recorded Python suites without model calls")
    comparison.add_argument("manifest", type=Path)
    comparison.add_argument("--format", choices=["markdown", "json"], default="markdown")
    comparison.add_argument("--out", type=Path)
    comparison.add_argument("--validate-only", action="store_true", help="Validate all artifacts without executing tests")
    suite_info = commands.add_parser("suite-info", help="Inspect source and suite identity for a recorded comparison")
    suite_info.add_argument("project", type=Path)
    suite_info.add_argument("--suite", type=Path, required=True)
    history = commands.add_parser("import-history")
    history.add_argument("repository", type=Path)
    history.add_argument("--buggy", required=True)
    history.add_argument("--fixed", required=True)
    history.add_argument("--module-path", required=True)
    history.add_argument("--contract-test", type=Path, required=True)
    history.add_argument("--out", type=Path, required=True)
    history.add_argument("--reviewer", required=True)
    history.add_argument("--requirement", required=True)
    history.add_argument("--authority", required=True)
    proposal = commands.add_parser("propose-contract")
    proposal.add_argument("project", type=Path)
    proposal.add_argument("--requirements", type=Path, required=True)
    proposal.add_argument("--out", type=Path, required=True)
    proposal.add_argument("--allow-code-upload", action="store_true")
    approval = commands.add_parser("approve-contract")
    approval.add_argument("project", type=Path)
    approval.add_argument("--variant", required=True)
    approval.add_argument("--reviewer", required=True)
    approval.add_argument("--reason", required=True)
    approval.add_argument("--out", type=Path, required=True)
    publication = commands.add_parser("publish")
    publication.add_argument("run_id")
    publication.add_argument("--allow-evidence-upload", action="store_true")
    commands.add_parser("demo", help="Run the curated local demonstration without model calls")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    return root


def _emit(value: dict | str, output: Path | None = None):
    text = value if isinstance(value, str) else json.dumps(value, indent=2)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {output}")
    else:
        print(text)


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    try:
        if arguments.command == "sandbox-build":
            subprocess.run([sys.executable, "-m", "pip", "download", "--dest", str(ROOT / ".build" / "wheels"),
                            "--platform", "manylinux2014_x86_64", "--python-version", "312", "--implementation", "cp",
                            "--only-binary=:all:", "pytest==8.4.2", "coverage==7.10.6"], check=True)
            subprocess.run(["docker", "build", "-f", "sandbox/Dockerfile", "-t", "testguard-runner:1", "."], cwd=ROOT, check=True)
            return 0
        if arguments.command == "doctor":
            from .azure import AzureConfig, AzureModel
            state = {"python": sys.version.split()[0], "interpreter": sys.executable, "azure_configured": False}
            try:
                config = AzureConfig.from_env()
                state["azure_configured"] = True
                state["deployment"] = config.deployment
                if arguments.probe:
                    model = AzureModel(config)
                    try:
                        response = model.complete([{"role": "user", "content": "Reply with OK."}], max_tokens=256)
                        state["azure_probe"] = response.choices[0].message.content
                    finally:
                        model.close()
            except ValueError as error:
                state["azure_note"] = str(error)
            try:
                process = subprocess.run(["docker", "image", "inspect", "testguard-runner:1", "--format", "{{.Id}}"],
                                         capture_output=True, text=True, timeout=15)
                state["sandbox_image"] = process.stdout.strip() if process.returncode == 0 else "not built"
            except (OSError, subprocess.TimeoutExpired):
                state["sandbox_image"] = "Docker unavailable"
            _emit(state)
            return 0
        store = Store(arguments.store, Runner(arguments.runner, allow_local=arguments.allow_local,
                                              image=os.getenv("TESTGUARD_RUNNER_IMAGE", "testguard-runner:1")))
        if arguments.command in {"freeze", "evaluate", "generate"}:
            case, suite = load_project(arguments.project, Path.cwd())
            if arguments.suite:
                suite = arguments.suite.read_text(encoding="utf-8")
            if arguments.command == "generate":
                if not arguments.allow_code_upload:
                    raise ValueError("Generation sends source to your Azure deployment; add --allow-code-upload after confirming approval")
                from .agent import generate
                result = generate(store, case, arm=arguments.arm, budget=arguments.budget, initial_suite=suite)
                _emit({"run_id": result["run_id"], "decision": result["report"]["decision"], "usage": result["usage"]})
            else:
                metadata = store.start(case, suite, budget=arguments.budget)
                if arguments.command == "freeze":
                    _emit(metadata)
                else:
                    if not suite:
                        raise ValueError("Provide suite_path in the project or --suite")
                    report = store.finalize(metadata["id"], suite)
                    print(markdown(report))
                    print(f"Run ID: {metadata['id']}")
        elif arguments.command in {"submit", "finalize"}:
            action = store.submit if arguments.command == "submit" else store.finalize
            report = action(arguments.run_id, arguments.suite.read_text(encoding="utf-8"))
            _emit(markdown(report))
        elif arguments.command == "report":
            report = store.report(arguments.run_id)
            value = markdown(report) if arguments.format == "markdown" else sarif(report) if arguments.format == "sarif" else report
            _emit(value, arguments.out)
        elif arguments.command == "check":
            report = store.report(arguments.run_id)
            passed = report["phase"] == "final" and report["decision"] == "meets_policy" and report["runner"]["isolated"]
            _emit({"run_id": arguments.run_id, "passed": passed, "decision": report["decision"]})
            return 0 if passed else 1
        elif arguments.command == "ci":
            from .ci import run_check
            return run_check(arguments.project, arguments.suite, store, arguments.out)
        elif arguments.command == "verify":
            case, metadata = store.load(arguments.run_id)
            valid = store.verify_events(arguments.run_id)
            if metadata["state"] == "final":
                store.report(arguments.run_id)
            _emit({"case_hash": case.fingerprint, "event_chain_valid": valid, "state": metadata["state"]})
            return 0 if valid else 1
        elif arguments.command == "review":
            _emit(store.review(arguments.run_id, arguments.finding, reviewer=arguments.reviewer,
                               decision=arguments.decision, comment=arguments.comment, review_seconds=arguments.seconds))
        elif arguments.command == "pilot-report":
            summary = pilot_summary(store)
            _emit(pilot_csv(summary) if arguments.csv else summary, arguments.out)
        elif arguments.command == "benchmark":
            if not arguments.allow_code_upload:
                raise ValueError("Benchmark generation requires explicit --allow-code-upload consent")
            from .benchmark import run_benchmark
            result = run_benchmark(arguments.manifest, store, repeats=arguments.repeats, budget=arguments.budget,
                                   arms=arguments.arms, deployments=arguments.deployments)
            _emit(result["summary"])
        elif arguments.command == "compare-suites":
            from .benchmark import compare_recorded_suites, load_recorded_comparison, render_recorded_comparison
            if arguments.validate_only:
                specification, workloads = load_recorded_comparison(arguments.manifest)
                _emit({"valid": True, "language": specification.language, "evidence_kind": specification.evidence_kind,
                       "reference": specification.reference, "workloads": len(workloads),
                       "suites": sum(len(workload["candidates"]) for workload in workloads),
                       "execution": "not started"}, arguments.out)
            else:
                result = compare_recorded_suites(arguments.manifest, store)
                _emit(result if arguments.format == "json" else render_recorded_comparison(result), arguments.out)
                return 1 if result["summary"]["errors"] else 0
        elif arguments.command == "suite-info":
            case, _ = load_project(arguments.project, Path.cwd())
            suite_path = arguments.suite.resolve()
            if not suite_path.is_relative_to(Path.cwd().resolve()) or not suite_path.is_file():
                raise ValueError("Choose a suite inside the workspace")
            if suite_path.stat().st_size > 250_000:
                raise ValueError("Recorded suites must be under 250 KB")
            suite = suite_path.read_text(encoding="utf-8")
            _emit({"language": "python", "module": case.module, "source_revision": case.source_revision,
                   "source_sha256": digest(case.source), "suite_sha256": digest(suite),
                   "execution": "not started", "hash_basis": "UTF-8 text with normalized newlines"})
        elif arguments.command == "import-history":
            from .history import import_pair
            _emit(import_pair(arguments.repository, arguments.buggy, arguments.fixed, arguments.module_path,
                              arguments.contract_test, arguments.out, reviewer=arguments.reviewer,
                              requirement=arguments.requirement, authority=arguments.authority))
        elif arguments.command == "propose-contract":
            if not arguments.allow_code_upload:
                raise ValueError("Contract proposals send source and requirements to Azure; explicit --allow-code-upload is required")
            from .contracts import propose
            case, _ = load_project(arguments.project, Path.cwd())
            _emit(propose(case, arguments.requirements, arguments.out, store.runner))
        elif arguments.command == "approve-contract":
            from .contracts import approve
            _emit(approve(arguments.project, arguments.variant, arguments.reviewer, arguments.reason, arguments.out))
        elif arguments.command == "publish":
            if not arguments.allow_evidence_upload:
                raise ValueError("Publishing includes source, tests, and execution output; explicit --allow-evidence-upload is required")
            from .cloud import publish
            _emit(publish(store, arguments.run_id))
        elif arguments.command == "demo":
            case, initial = load_project(ROOT / "testguard.demo.json", ROOT)
            improved = (ROOT / "examples" / "reviewed_suite.py").read_text(encoding="utf-8")
            for label, suite in (("Curated: bug-preserving suite", initial), ("Curated: reviewed suite", improved)):
                metadata = store.start(case, suite, label=label)
                print(f"Evaluating {label} ...", flush=True)
                report = store.finalize(metadata["id"], suite)
                print(markdown(report), flush=True)
                print(f"Run ID: {metadata['id']}", flush=True)
            print("Curated local execution complete. No model was called. Open the review app with testguard serve.")
        elif arguments.command == "serve":
            import uvicorn
            from .api import create_app
            print(f"TestGuard: http://127.0.0.1:{arguments.port}")
            uvicorn.run(create_app(store), host="127.0.0.1", port=arguments.port, access_log=False)
        return 0
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        print(f"TestGuard: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())