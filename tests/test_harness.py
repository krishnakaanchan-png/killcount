import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from killcount import harness


class PortableHarnessTests(unittest.TestCase):
    def test_runner_uses_active_interpreter(self):
        self.assertEqual(harness.PYTHON, sys.executable)
        with patch.object(harness.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "passed", "")
            status, output = harness._run_pytest(Path.cwd(), "test_example.py", 10)
        self.assertEqual(run.call_args.args[0][0], sys.executable)
        self.assertEqual((status, output), (0, "passed"))

    def test_timeout_is_reported_explicitly(self):
        with patch.object(harness.subprocess, "run", side_effect=subprocess.TimeoutExpired("pytest", 10)):
            self.assertEqual(harness._run_pytest(Path.cwd(), "test_example.py", 10), (124, "TIMEOUT"))