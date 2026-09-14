from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ElementTree
from pathlib import Path


def execute(input_path: Path, module: str, timeout: int, coverage: bool) -> dict:
    started = time.monotonic()
    result = {"status": "infrastructure_error", "tests": 0, "failures": 0, "errors": 0,
              "skipped": 0, "coverage": None, "output": "", "seconds": 0.0}
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        for filename in (f"{module}.py", "test_candidate.py"):
            shutil.copyfile(input_path / filename, work / filename)
        command = [sys.executable, "-m"]
        if coverage:
            command += ["coverage", "run", f"--include={module}.py", "-m"]
        command += ["pytest", "-q", "--no-header", "-p", "no:cacheprovider",
                    "--junitxml=result.xml", "--basetemp=pytest-temp", "test_candidate.py"]
        environment = os.environ.copy()
        environment.update({"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONHASHSEED": "0",
                            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"})
        with tempfile.TemporaryFile() as output:
            try:
                process = subprocess.run(command, cwd=work, env=environment,
                                         stdout=output, stderr=subprocess.STDOUT, timeout=timeout)
            except subprocess.TimeoutExpired:
                result["status"] = "timeout"
                result["output"] = "pytest exceeded the resource budget"
            else:
                output.seek(0, 2)
                output.seek(max(0, output.tell() - 8000))
                result["output"] = output.read().decode("utf-8", errors="replace")
                report = work / "result.xml"
                if report.exists():
                    try:
                        cases = list(ElementTree.parse(report).getroot().iter("testcase"))
                        result["tests"] = len(cases)
                        result["failures"] = sum(case.find("failure") is not None for case in cases)
                        result["errors"] = sum(case.find("error") is not None for case in cases)
                        result["skipped"] = sum(case.find("skipped") is not None for case in cases)
                        if process.returncode in (2, 3, 4) or result["errors"]:
                            result["status"] = "invalid"
                        elif process.returncode == 5 or len(cases) == result["skipped"]:
                            result["status"] = "untested"
                        elif process.returncode == 0 and not result["failures"]:
                            result["status"] = "passed"
                        elif process.returncode == 1 and result["failures"]:
                            result["status"] = "failed"
                    except (ElementTree.ParseError, OSError):
                        result["output"] += "\nInvalid pytest result document"
                if coverage and result["status"] in {"passed", "failed"}:
                    converted = subprocess.run([sys.executable, "-m", "coverage", "json", "-o", "coverage.json"],
                                               cwd=work, env=environment, capture_output=True, timeout=10)
                    if converted.returncode == 0:
                        data = json.loads((work / "coverage.json").read_text(encoding="utf-8"))
                        result["coverage"] = data["totals"]["percent_covered"]
    result["seconds"] = round(time.monotonic() - started, 3)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--module", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--coverage", action="store_true")
    arguments = parser.parse_args()
    try:
        print(json.dumps(execute(arguments.input, arguments.module, arguments.timeout, arguments.coverage)))
    except Exception as error:
        print(json.dumps({"status": "infrastructure_error", "output": f"{type(error).__name__}: {error}"}))