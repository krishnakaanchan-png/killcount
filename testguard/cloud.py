from __future__ import annotations

import json
import os
import re
from urllib.parse import urlsplit

from .cases import FrozenCase, digest
from .store import Store


def evidence_bundle(store: Store, run_id: str) -> dict:
    report = store.report(run_id)
    case, metadata = store.load(run_id)
    if report["phase"] != "final" or not report["runner"]["isolated"]:
        raise ValueError("Only finalized, isolated evidence can be published")
    suite = (store.directory(run_id) / "final-suite.py").read_text(encoding="utf-8")
    return {"schema_version": 1, "metadata": metadata, "case": case.to_dict(), "suite": suite, "report": report}


def validate_bundle(bundle: dict) -> dict:
    case = FrozenCase.from_dict(bundle["case"])
    report = bundle["report"]
    metadata = bundle["metadata"]
    if (report["phase"] != "final" or report["case_hash"] != case.fingerprint
            or report["suite_hash"] != digest(bundle["suite"])
            or metadata["report_hash"] != digest(json.dumps(report, sort_keys=True))):
        raise ValueError("Published evidence integrity check failed")
    return report


def _account_url() -> str:
    url = os.getenv("TESTGUARD_STORAGE_ACCOUNT_URL", "")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not (parsed.hostname or "").endswith((".blob.core.windows.net", ".blob.core.usgovcloudapi.net"))
            or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
        raise ValueError("Set TESTGUARD_STORAGE_ACCOUNT_URL to an Azure Blob account HTTPS URL")
    return url


def publish(store: Store, run_id: str) -> dict:
    from azure.identity import DefaultAzureCredential
    from azure.storage.blob import BlobServiceClient, ContentSettings
    bundle = evidence_bundle(store, run_id)
    content = json.dumps(bundle, ensure_ascii=True).encode()
    if len(content) > 20_000_000:
        raise ValueError("Evidence bundle exceeds 20 MB")
    container = os.getenv("TESTGUARD_STORAGE_CONTAINER", "evidence")
    with DefaultAzureCredential(exclude_interactive_browser_credential=True) as credential:
        with BlobServiceClient(_account_url(), credential=credential) as service:
            blob = service.get_blob_client(container, f"{run_id}.json")
            blob.upload_blob(content, overwrite=False, content_settings=ContentSettings(content_type="application/json"))
    return {"run_id": run_id, "blob": f"{container}/{run_id}.json", "suite_hash": bundle["report"]["suite_hash"],
            "case_hash": bundle["report"]["case_hash"], "authentication": "Microsoft Entra ID", "overwrite": False}


class AzureEvidenceReader:
    def report(self, run_id: str) -> dict:
        if not re.fullmatch(r"[0-9a-f]{12}", run_id):
            raise ValueError("Invalid run ID")
        from azure.core.exceptions import ResourceNotFoundError
        from azure.identity import DefaultAzureCredential
        from azure.storage.blob import BlobServiceClient
        try:
            with DefaultAzureCredential(exclude_interactive_browser_credential=True) as credential:
                with BlobServiceClient(_account_url(), credential=credential) as service:
                    blob = service.get_blob_client(os.getenv("TESTGUARD_STORAGE_CONTAINER", "evidence"), f"{run_id}.json")
                    if blob.get_blob_properties().size > 20_000_000:
                        raise ValueError("Evidence bundle exceeds 20 MB")
                    return validate_bundle(json.loads(blob.download_blob(max_concurrency=1).readall()))
        except ResourceNotFoundError as error:
            raise ValueError("No published evidence exists for that run") from error