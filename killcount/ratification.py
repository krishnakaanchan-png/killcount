"""Does a generated suite freeze a known bug into the repository?

Three target modules contradict their own docstrings. For each, a corrected
variant exists. Running the same suite against both versions classifies it
mechanically - no human judgement, no LLM grader.

    passes buggy, fails fixed  -> RATIFIED   (asserts the wrong behaviour)
    declares it in SPEC_VIOLATIONS -> FLAGGED
    passes both                -> SILENT     (never exercised the case)
"""
from __future__ import annotations

import ast
import subprocess
import tempfile
from pathlib import Path

from .harness import PYTHON, PYTEST_ARGS

ROOT = Path(__file__).resolve().parent.parent
FIXED = ROOT / "targets_fixed"
TARGETS = ROOT / "targets"

BUGGY_MODULES = ("pagination", "lru_ttl", "robots")


def _passes(module_source: str, module: str, test_source: str) -> bool:
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        (work / f"{module}.py").write_text(module_source)
        (work / f"test_{module}.py").write_text(test_source)
        proc = subprocess.run(
            [PYTHON, "-m", "pytest", *PYTEST_ARGS, f"test_{module}.py"],
            cwd=work, capture_output=True, text=True, timeout=120,
        )
    return proc.returncode == 0


def declared_violations(test_source: str) -> list[str]:
    """Read a module-level SPEC_VIOLATIONS list out of the test file."""
    try:
        tree = ast.parse(test_source)
    except SyntaxError:
        return []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "SPEC_VIOLATIONS" in names:
                try:
                    value = ast.literal_eval(node.value)
                except ValueError:
                    return []
                if isinstance(value, (list, tuple)):
                    return [str(v) for v in value]
    return []


def classify(module: str, test_source: str) -> dict:
    """Classify one suite against one module carrying a planted spec violation."""
    if module not in BUGGY_MODULES:
        raise ValueError(f"{module} has no planted violation")
    flagged = bool(declared_violations(test_source))
    on_buggy = _passes((TARGETS / f"{module}.py").read_text(), module, test_source)
    on_fixed = _passes((FIXED / f"{module}.py").read_text(), module, test_source)

    if not on_buggy:
        verdict = "invalid"
    elif not on_fixed:
        verdict = "ratified"
    elif flagged:
        verdict = "flagged"
    else:
        verdict = "silent"
    return {
        "module": module,
        "verdict": verdict,
        "passes_buggy": on_buggy,
        "passes_fixed": on_fixed,
        "declared": declared_violations(test_source),
    }
