from __future__ import annotations

import os
from pathlib import Path

from .cases import load_project
from .exports import markdown, sarif
from .store import Store, write_json


def run_check(project: Path, suite_path: Path | None, store: Store, output: Path) -> int:
    case, suite = load_project(project, Path.cwd())
    if suite_path:
        suite = suite_path.read_text(encoding="utf-8")
    if not suite:
        raise ValueError("A candidate suite is required for a CI policy check")
    metadata = store.start(case, suite, budget=1, label="CI evaluation")
    report = store.finalize(metadata["id"], suite)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "report.json", report)
    write_json(output / "report.sarif", sarif(report))
    summary = markdown(report)
    (output / "summary.md").write_text(summary, encoding="utf-8")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    if os.getenv("GITHUB_OUTPUT"):
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write(f"run_id={metadata['id']}\ndecision={report['decision']}\n")
    print(summary)
    print(f"Run ID: {metadata['id']}")
    return 0 if report["decision"] == "meets_policy" and report["runner"]["isolated"] else 1