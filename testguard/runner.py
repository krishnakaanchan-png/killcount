from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunResult:
    status: str
    tests: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    coverage: float | None = None
    output: str = ""
    seconds: float = 0.0

    @property
    def passed(self) -> bool:
        return self.status == "passed"

    def to_dict(self) -> dict:
        return asdict(self)


class Runner:
    def __init__(self, mode: str = "docker", *, allow_local: bool = False,
                 image: str = "testguard-runner:1", timeout: int = 30):
        if mode not in {"docker", "local"}:
            raise ValueError("Runner must be docker or local")
        if mode == "local" and not allow_local:
            raise ValueError("Local execution is not a sandbox; explicitly allow it for trusted code only")
        if not 1 <= timeout <= 120:
            raise ValueError("Timeout must be between 1 and 120 seconds")
        self.mode = mode
        self.image = image
        self.timeout = timeout
        self._image_digest = None
        self._image_inspected = False

    @property
    def identity(self) -> dict:
        if self.mode == "docker" and not self._image_inspected:
            self._image_inspected = True
            try:
                process = subprocess.run(["docker", "image", "inspect", self.image, "--format", "{{.Id}}"],
                                         capture_output=True, text=True, timeout=10)
                value = process.stdout.strip()
                if process.returncode == 0 and re.fullmatch(r"sha256:[0-9a-f]{64}", value):
                    self._image_digest = value
            except (OSError, subprocess.TimeoutExpired):
                self._image_digest = None
        return {"mode": self.mode, "image": self.image if self.mode == "docker" else None,
                "image_digest": self._image_digest,
                "python": sys.version.split()[0] if self.mode == "local" else "image-defined",
                "timeout": self.timeout, "isolated": self.mode == "docker"}

    def command(self, directory: Path, name: str, coverage: bool) -> list[str]:
        options = ["--module", name, "--timeout", str(self.timeout)]
        if coverage:
            options.append("--coverage")
        if self.mode == "local":
            return [sys.executable, "-I", str(Path(__file__).with_name("worker.py")),
                    "--input", str(directory), *options]
        return ["docker", "run", "--rm", "--pull", "never", "--name", f"testguard-{directory.name}",
                "--network", "none", "--read-only", "--user", "65532:65532",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                "--pids-limit", "96", "--memory", "256m", "--cpus", "1",
                "--tmpfs", "/tmp:rw,nosuid,nodev,size=67108864,mode=1777",
                "--mount", f"type=bind,source={directory},target=/input,readonly",
                "--env", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1", "--env", "PYTHONHASHSEED=0",
                self.image, "python", "-I", "/opt/testguard/worker.py", "--input", "/input", *options]

    def run(self, module: str, source: str, suite: str, *, coverage: bool = False) -> RunResult:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", module) or module.startswith("test_"):
            raise ValueError("Use a bare Python module name that does not start with test_")
        if max(len(source.encode()), len(suite.encode())) > 250_000:
            raise ValueError("Source and suite must each be under 250 KB")
        for label, text in (("module", source), ("suite", suite)):
            try:
                compile(text, f"<{label}>", "exec")
            except (SyntaxError, ValueError) as error:
                return RunResult("invalid", output=f"{label}: {error}")
        with tempfile.TemporaryDirectory(prefix=f"tg-{uuid.uuid4().hex[:8]}-") as temporary:
            directory = Path(temporary)
            (directory / f"{module}.py").write_text(source, encoding="utf-8")
            (directory / "test_candidate.py").write_text(suite, encoding="utf-8")
            environment = os.environ.copy() if self.mode == "docker" else self._local_environment(directory)
            try:
                process = subprocess.run(self.command(directory, module, coverage),
                                         capture_output=True, text=True, encoding="utf-8", errors="replace",
                                         timeout=self.timeout + 20, env=environment)
            except subprocess.TimeoutExpired:
                if self.mode == "docker":
                    subprocess.run(["docker", "rm", "-f", f"testguard-{directory.name}"],
                                   capture_output=True, timeout=15)
                return RunResult("timeout", output="Execution exceeded the resource budget")
            except OSError as error:
                return RunResult("infrastructure_error", output=str(error))
            if process.returncode:
                return RunResult("infrastructure_error", output=(process.stderr or process.stdout)[-8000:])
            try:
                data = json.loads(process.stdout)
                result = RunResult(**data)
                if result.status not in {"passed", "failed", "invalid", "untested", "timeout", "infrastructure_error"}:
                    raise ValueError("Unknown execution status")
                return result
            except (TypeError, ValueError):
                return RunResult("infrastructure_error", output="Worker returned an invalid result")

    @staticmethod
    def _local_environment(directory: Path) -> dict:
        allowed = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT"}
        environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        environment.update({"TEMP": str(directory), "TMP": str(directory), "HOME": str(directory),
                            "USERPROFILE": str(directory), "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                            "PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8", "TZ": "UTC"})
        return environment