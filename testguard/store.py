from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from killcount import mutate

from .cases import FrozenCase, digest
from .evaluate import assess
from .runner import Runner


def write_json(path: Path, value: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, ensure_ascii=True)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class Store:
    def __init__(self, root: Path | str = ".testguard", runner: Runner | None = None):
        self.root = Path(root).resolve()
        self.runner = runner or Runner()
        self.root.mkdir(parents=True, exist_ok=True)

    def directory(self, run_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{12}", run_id):
            raise ValueError("Invalid run ID")
        path = self.root / run_id
        if not path.is_dir() or path.is_symlink():
            raise ValueError("Unknown run")
        return path

    @contextmanager
    def _lock(self, directory: Path):
        path = directory / ".lock"
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as error:
            raise ValueError("This run is busy; another operation holds its lock") from error
        os.close(descriptor)
        try:
            yield
        finally:
            path.unlink(missing_ok=True)

    def start(self, case: FrozenCase, suite: str = "", *, budget: int = 6, label: str = "manual") -> dict:
        if not 1 <= budget <= 20:
            raise ValueError("Submission budget must be between 1 and 20")
        run_id = uuid.uuid4().hex[:12]
        directory = self.root / run_id
        directory.mkdir()
        metadata = {"id": run_id, "module": case.module, "label": label, "state": "open", "budget": budget,
                    "submissions": 0, "witness_calls": 0, "case_hash": case.fingerprint,
                    "created_at": datetime.now(timezone.utc).isoformat()}
        write_json(directory / "case.json", case.to_dict())
        write_json(directory / "run.json", metadata)
        (directory / "initial.py").write_text(suite, encoding="utf-8")
        self.event(run_id, "frozen", {"case_hash": case.fingerprint, "source_revision": case.source_revision})
        return metadata

    def load(self, run_id: str) -> tuple[FrozenCase, dict]:
        directory = self.directory(run_id)
        metadata = json.loads((directory / "run.json").read_text(encoding="utf-8"))
        case = FrozenCase.from_dict(json.loads((directory / "case.json").read_text(encoding="utf-8")))
        if case.fingerprint != metadata["case_hash"]:
            raise ValueError("Frozen case integrity check failed")
        return case, metadata

    def event(self, run_id: str, kind: str, data: dict) -> None:
        path = self.directory(run_id) / "events.jsonl"
        previous = ""
        if path.exists():
            lines = path.read_text(encoding="utf-8").splitlines()
            previous = json.loads(lines[-1])["hash"] if lines else ""
        record = {"at": datetime.now(timezone.utc).isoformat(), "type": kind, "data": data, "previous": previous}
        record["hash"] = digest(json.dumps(record, sort_keys=True))
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record) + "\n")

    def verify_events(self, run_id: str) -> bool:
        previous = ""
        for line in (self.directory(run_id) / "events.jsonl").read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            recorded_hash = event.pop("hash")
            if event["previous"] != previous or digest(json.dumps(event, sort_keys=True)) != recorded_hash:
                return False
            previous = recorded_hash
        return True

    def submit(self, run_id: str, suite: str) -> dict:
        directory = self.directory(run_id)
        with self._lock(directory):
            case, metadata = self.load(run_id)
            if metadata["state"] != "open":
                raise ValueError("Finalized or locked runs cannot receive further feedback")
            if metadata["submissions"] >= metadata["budget"]:
                raise ValueError("Submission budget exhausted")
            metadata["submissions"] += 1
            submission = metadata["submissions"]
            write_json(directory / "run.json", metadata)
            (directory / f"suite-{submission}.py").write_text(suite, encoding="utf-8")
            report = assess(case, suite, self.runner)
            report.update({"run_id": run_id, "submission": submission})
            write_json(directory / f"submission-{submission}.json", report)
            write_json(directory / "latest.json", report)
            self.event(run_id, "submission", {"number": submission, "suite_hash": digest(suite),
                                               "valid": report["valid"], "decision": report["decision"],
                                               "faults": report["faults"]})
            return report

    def finalize(self, run_id: str, suite: str) -> dict:
        directory = self.directory(run_id)
        with self._lock(directory):
            case, metadata = self.load(run_id)
            suite_hash = digest(suite)
            if metadata["state"] == "final":
                if metadata["suite_hash"] != suite_hash:
                    raise ValueError("A finalized run cannot evaluate a different suite")
                return self.report(run_id)
            if metadata["state"] == "locked" and metadata["suite_hash"] != suite_hash:
                raise ValueError("Suite was locked before held-out evaluation")
            metadata.update({"state": "locked", "suite_hash": suite_hash})
            write_json(directory / "run.json", metadata)
            (directory / "final-suite.py").write_text(suite, encoding="utf-8")
            self.event(run_id, "locked", {"suite_hash": suite_hash})
            report = assess(case, suite, self.runner, phase="final")
            report["run_id"] = run_id
            report_hash = digest(json.dumps(report, sort_keys=True))
            write_json(directory / "report.json", report)
            metadata.update({"state": "final", "decision": report["decision"], "report_hash": report_hash})
            write_json(directory / "run.json", metadata)
            self.event(run_id, "finalized", {"suite_hash": suite_hash, "decision": report["decision"], "report_hash": report_hash})
            from .telemetry import emit_summary
            try:
                telemetry = emit_summary(report)
            except Exception as error:
                telemetry = f"unavailable:{type(error).__name__}"
            if telemetry != "disabled":
                self.event(run_id, "telemetry", {"status": telemetry})
            return report

    def report(self, run_id: str) -> dict:
        directory = self.directory(run_id)
        path = directory / "report.json"
        if not path.exists():
            path = directory / "latest.json"
        if not path.exists():
            raise ValueError("No evaluation has been recorded yet")
        report = json.loads(path.read_text(encoding="utf-8"))
        if report["phase"] == "final":
            case, metadata = self.load(run_id)
            suite = (directory / "final-suite.py").read_text(encoding="utf-8")
            if (report["case_hash"] != case.fingerprint or report["suite_hash"] != digest(suite)
                    or metadata.get("report_hash") != digest(json.dumps(report, sort_keys=True))
                    or not self.verify_events(run_id)):
                raise ValueError("Final evidence integrity check failed; rerun from trusted source")
        return report

    def witness(self, run_id: str, mutation_id: str, suite: str) -> dict:
        directory = self.directory(run_id)
        with self._lock(directory):
            case, metadata = self.load(run_id)
            if metadata["state"] != "open":
                raise ValueError("Witness feedback is unavailable after finalization")
            if metadata.get("witness_calls", 0) >= metadata["budget"] * 2:
                raise ValueError("Witness budget exhausted")
            specs = [spec for spec in case.mutations if spec["partition"] == "feedback" and spec["id"] == mutation_id]
            if not specs:
                raise ValueError("Unknown feedback mutation")
            changed = mutate.apply_spec(case.source, specs[0])
            if changed is None:
                raise ValueError("Mutation did not apply")
            metadata["witness_calls"] = metadata.get("witness_calls", 0) + 1
            write_json(directory / "run.json", metadata)
            original = self.runner.run(case.module, case.source, suite)
            mutated = self.runner.run(case.module, changed, suite)
            result = {"mutation_id": mutation_id, "verified": original.passed and mutated.status == "failed",
                      "original": original.to_dict(), "mutated": mutated.to_dict(), "witness_hash": digest(suite)}
            self.event(run_id, "witness", result)
            return result

    def review(self, run_id: str, finding_id: str, *, reviewer: str, decision: str,
               comment: str, review_seconds: float | None = None) -> dict:
        if decision not in {"accepted", "dismissed", "needs_changes"}:
            raise ValueError("Invalid review decision")
        if not reviewer.strip() or not comment.strip():
            raise ValueError("Review requires a reviewer and rationale")
        if review_seconds is not None and not 0 <= review_seconds <= 86400:
            raise ValueError("Review duration must be between 0 and 86400 seconds")
        report = self.report(run_id)
        ids = {finding["id"] for finding in report["mutations"] + report["variants"]}
        if finding_id not in ids:
            raise ValueError("Unknown finding")
        row = {"finding_id": finding_id, "reviewer": reviewer, "decision": decision, "comment": comment,
               "review_seconds": review_seconds, "at": datetime.now(timezone.utc).isoformat()}
        directory = self.directory(run_id)
        with self._lock(directory):
            path = directory / "reviews.json"
            reviews = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
            reviews.append(row)
            write_json(path, reviews)
            self.event(run_id, "review", row)
        return row

    def list_runs(self) -> list[dict]:
        paths = sorted(self.root.glob("*/run.json"), key=lambda path: path.stat().st_mtime, reverse=True)
        return [json.loads(path.read_text(encoding="utf-8")) for path in paths[:100]]