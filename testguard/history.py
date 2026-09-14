from __future__ import annotations

import re
import subprocess
from pathlib import Path, PurePosixPath

from .cases import digest
from .store import write_json


def import_pair(repository: Path, buggy_revision: str, fixed_revision: str, module_path: str,
                contract_test: Path, output: Path, *, reviewer: str, requirement: str, authority: str) -> dict:
    selected = PurePosixPath(module_path.replace("\\", "/"))
    if selected.is_absolute() or ".." in selected.parts or ":" in str(selected) or selected.suffix != ".py":
        raise ValueError("Select a repository-relative Python module")
    if not all(value.strip() for value in (reviewer, requirement, authority)):
        raise ValueError("Historical evidence requires a reviewer, requirement, and acceptance reference")

    def git(*arguments: str) -> str:
        process = subprocess.run(["git", "-C", str(repository.resolve()), *arguments], capture_output=True,
                                 text=True, encoding="utf-8", errors="strict", timeout=30, check=True)
        return process.stdout

    def commit(revision: str) -> str:
        resolved = git("rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}").strip()
        if not re.fullmatch(r"[0-9a-f]{40,64}", resolved):
            raise ValueError("Revision did not resolve to a commit")
        return resolved

    buggy_commit = commit(buggy_revision)
    fixed_commit = commit(fixed_revision)
    buggy = git("show", f"{buggy_commit}:{selected}")
    fixed = git("show", f"{fixed_commit}:{selected}")
    contract = contract_test.read_text(encoding="utf-8")
    for source in (buggy, fixed, contract):
        if len(source.encode()) > 250_000:
            raise ValueError("Historical example exceeds the single-module scope")
        compile(source, "<historical-evidence>", "exec")
    if buggy == fixed:
        raise ValueError("The selected module is identical at both revisions")
    if output.exists():
        raise ValueError("Choose a new output directory; existing evidence is never overwritten")
    output.mkdir(parents=True)
    (output / "original.py").write_text(fixed, encoding="utf-8")
    (output / "historical_bug.py").write_text(buggy, encoding="utf-8")
    (output / "contract.py").write_text(contract, encoding="utf-8")
    project = {"module": selected.stem, "source_path": "original.py", "source_revision": fixed_commit,
               "origin": f"Historical pair from {repository.name}; reviewer-supplied acceptance reference: {authority}",
               "variants": [{"id": "historical-regression", "kind": "bug", "source_path": "historical_bug.py",
                             "contract_test_path": "contract.py", "requirement": requirement, "authority": authority,
                             "reviewer": reviewer, "review": "approved", "reason": "Reviewer supplied the accepted fix and regression requirement",
                             "partition": "holdout"}]}
    write_json(output / "project.json", project)
    provenance = {"buggy_commit": buggy_commit, "fixed_commit": fixed_commit, "module_path": str(selected),
                  "buggy_sha256": digest(buggy), "fixed_sha256": digest(fixed), "contract_sha256": digest(contract),
                  "reviewer": reviewer, "authority": authority, "execution_verified": False,
                  "note": "The evaluator must still confirm that the contract passes on the fix and fails on the bug."}
    write_json(output / "provenance.json", provenance)
    return provenance