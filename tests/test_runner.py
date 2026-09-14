import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from testguard.runner import Runner


class RunnerTests(unittest.TestCase):
    def test_local_execution_requires_consent(self):
        with self.assertRaisesRegex(ValueError, "not a sandbox"):
            Runner("local")

    def test_docker_command_enforces_isolation(self):
        command = Runner().command(Path("/case"), "sample", False)
        for flag in ("--read-only", "--cap-drop", "--pids-limit", "--memory", "--cpus"):
            self.assertIn(flag, command)
        self.assertEqual(command[command.index("--network") + 1], "none")
        self.assertIn("no-new-privileges", command)
        self.assertTrue(command[command.index("--mount") + 1].endswith("readonly"))

    def test_local_environment_does_not_inherit_secrets(self):
        with patch.dict("os.environ", {"AZURE_OPENAI_API_KEY": "not-a-real-key", "PATH": "tools"}, clear=True):
            environment = Runner._local_environment(Path("/case"))
        self.assertNotIn("AZURE_OPENAI_API_KEY", environment)
        self.assertEqual(environment["PATH"], "tools")

    def test_infrastructure_failure_is_not_a_kill(self):
        with patch("testguard.runner.subprocess.run", return_value=subprocess.CompletedProcess([], 125, "", "image missing")):
            result = Runner().run("sample", "value = 1", "def test_value(): assert True")
        self.assertEqual(result.status, "infrastructure_error")

    def test_worker_results_are_structured(self):
        output = json.dumps({"status": "passed", "tests": 1})
        with patch("testguard.runner.subprocess.run", return_value=subprocess.CompletedProcess([], 0, output, "")):
            result = Runner().run("sample", "value = 1", "def test_value(): assert True")
        self.assertTrue(result.passed)

    def test_invalid_source_is_rejected_without_execution(self):
        with patch("testguard.runner.subprocess.run") as run:
            result = Runner().run("sample", "def", "def test_value(): assert True")
        run.assert_not_called()
        self.assertEqual(result.status, "invalid")

    def test_module_path_cannot_escape_workdir(self):
        with self.assertRaises(ValueError):
            Runner().run("../escape", "value = 1", "")