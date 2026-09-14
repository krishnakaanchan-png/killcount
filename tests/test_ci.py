import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from testguard.ci import run_check
from testguard.runner import RunResult
from testguard.store import Store


class RunnerStub:
    identity = {"isolated": True}

    def run(self, *args, **kwargs):
        return RunResult("passed", tests=1)


class CIGateTests(unittest.TestCase):
    def test_missing_contract_evidence_does_not_pass_gate(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            (root / "module.py").write_text("def inc(value):\n    return value + 1\n")
            (root / "suite.py").write_text("suite")
            (root / "project.json").write_text(json.dumps({"module": "sample", "source_path": "module.py", "suite_path": "suite.py"}))
            store = Store(root / "runs", RunnerStub())
            with patch.dict("os.environ", {}, clear=True), contextlib.redirect_stdout(io.StringIO()):
                status = run_check(root / "project.json", None, store, root / "out")
            self.assertEqual(status, 1)
            self.assertTrue((root / "out" / "report.sarif").exists())
            self.assertTrue((root / "out" / "summary.md").exists())