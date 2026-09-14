import os

import pytest

from testguard.runner import Runner


pytestmark = [pytest.mark.docker, pytest.mark.skipif(os.getenv("TESTGUARD_DOCKER_TESTS") != "1",
                                                   reason="Set TESTGUARD_DOCKER_TESTS=1 after building the sandbox")]
SOURCE = "def add(left, right):\n    return left + right\n"


@pytest.mark.parametrize("suite,status", [
    ("import sample\ndef test_add(): assert sample.add(2, 3) == 5", "passed"),
    ("import sample\ndef test_add(): assert sample.add(2, 3) == 6", "failed"),
    ("import missing_package\ndef test_add(): assert True", "invalid"),
    ("import pytest\n@pytest.mark.skip(reason='deliberate')\ndef test_add(): assert False", "untested"),
])
def test_real_pytest_outcome_classification(suite, status):
    result = Runner().run("sample", SOURCE, suite)
    assert result.status == status, result.output


def test_container_has_no_network_secrets_or_writable_input():
    suite = '''import os
import pathlib
import socket
import pytest

def test_execution_boundary():
    assert os.getuid() != 0
    assert "AZURE_OPENAI_API_KEY" not in os.environ
    with pytest.raises(OSError):
        pathlib.Path("/input/escape.txt").write_text("no")
    with pytest.raises(OSError):
        pathlib.Path("/opt/testguard/worker.py").write_text("no")
    with pytest.raises(OSError):
        socket.create_connection(("1.1.1.1", 443), timeout=0.3)
'''
    result = Runner().run("sample", SOURCE, suite)
    assert result.passed, result.output


def test_timeout_is_inconclusive_not_detected():
    result = Runner(timeout=1).run("sample", SOURCE, "def test_loop():\n    while True:\n        pass\n")
    assert result.status == "timeout"