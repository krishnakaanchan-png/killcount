"""Evaluate a candidate test suite against the frozen mutant set.

The contract is deliberately strict. A suite scores nothing unless it passes on
the unmutated module first, which stops a suite from "killing" mutants by being
broken in a way that fails everywhere.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, asdict
from pathlib import Path

from . import mutate, manifest

ROOT = Path(__file__).resolve().parent.parent
PYTHON = str(ROOT / ".venv" / "bin" / "python")
PYTEST_ARGS = ["-q", "--no-header", "-p", "no:cacheprovider"]


@dataclass
class SuiteResult:
    module: str
    clean_pass: bool
    n_tests: int
    n_asserts: int
    tests_without_assert: int
    killed: int = 0
    survived: int = 0
    timed_out: int = 0
    total: int = 0
    survivors: list[dict] = field(default_factory=list)
    line_coverage: float = 0.0
    clean_output: str = ""
    wall_seconds: float = 0.0

    @property
    def score(self) -> float:
        if not self.clean_pass or self.total == 0:
            return 0.0
        return self.killed / self.total

    def to_dict(self) -> dict:
        d = asdict(self)
        d["score"] = self.score
        return d


def _run_pytest(workdir: Path, test_file: str, timeout: float) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            [PYTHON, "-m", "pytest", *PYTEST_ARGS, test_file],
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _static_test_stats(test_source: str) -> tuple[int, int, int]:
    """(test count, assert count, tests containing no assert at all)."""
    try:
        tree = ast.parse(test_source)
    except SyntaxError:
        return 0, 0, 0
    tests = [
        n for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")
    ]
    asserts = 0
    bare = 0
    for fn in tests:
        found = [n for n in ast.walk(fn) if isinstance(n, ast.Assert)]
        raises = [
            n for n in ast.walk(fn)
            if isinstance(n, ast.withitem) or (isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "raises")
        ]
        asserts += len(found)
        if not found and not raises:
            bare += 1
    return len(tests), asserts, bare


def _coverage(workdir: Path, module: str, test_file: str, timeout: float) -> float:
    cmd = [PYTHON, "-m", "coverage", "run", f"--include={module}.py", "-m", "pytest", *PYTEST_ARGS, test_file]
    try:
        subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout)
        subprocess.run([PYTHON, "-m", "coverage", "json", "-o", "cov.json", "-q"],
                       cwd=workdir, capture_output=True, text=True, timeout=timeout)
        data = json.loads((workdir / "cov.json").read_text())
    except Exception:
        return 0.0
    return float(data.get("totals", {}).get("percent_covered", 0.0))


def evaluate(module: str, test_source: str, workers: int = 8, with_coverage: bool = True) -> SuiteResult:
    import time

    started = time.time()
    drift = manifest.verify()
    if module in drift:
        raise RuntimeError(f"{module}.py has changed since the manifest was frozen")

    data = manifest.load()["modules"][module]
    clean_source = (manifest.TARGETS / f"{module}.py").read_text()
    test_name = f"test_{module}.py"
    n_tests, n_asserts, bare = _static_test_stats(test_source)

    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        (work / f"{module}.py").write_text(clean_source)
        (work / test_name).write_text(test_source)
        code, out = _run_pytest(work, test_name, timeout=120)
        clean_pass = code == 0
        cov = _coverage(work, module, test_name, 120) if (clean_pass and with_coverage) else 0.0

    result = SuiteResult(
        module=module,
        clean_pass=clean_pass,
        n_tests=n_tests,
        n_asserts=n_asserts,
        tests_without_assert=bare,
        line_coverage=cov,
        clean_output=out[-4000:],
    )
    if not clean_pass:
        result.wall_seconds = time.time() - started
        return result

    live = [m for m in data["mutants"] if not m["trivial"] and not m["equivalent"]]
    result.total = len(live)

    def check(spec: dict) -> tuple[dict, str]:
        mutated = mutate.apply_spec(clean_source, spec)
        if mutated is None:
            return spec, "skip"
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            (work / f"{module}.py").write_text(mutated)
            (work / test_name).write_text(test_source)
            code, _ = _run_pytest(work, test_name, timeout=30)
        if code == 124:
            return spec, "timeout"
        return spec, ("killed" if code != 0 else "survived")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for spec, verdict in pool.map(check, live):
            if verdict == "killed":
                result.killed += 1
            elif verdict == "timeout":
                result.timed_out += 1
                result.killed += 1
            elif verdict == "survived":
                result.survived += 1
                result.survivors.append({
                    "id": spec["id"], "op": spec["op"], "lineno": spec["lineno"],
                    "before": spec["before"], "after": spec["after"],
                })
            else:
                result.total -= 1

    result.wall_seconds = time.time() - started
    return result
