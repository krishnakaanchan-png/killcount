"""Separate killable survivors from equivalent mutants.

Deciding whether a mutant is semantically equivalent to the original is
undecidable in general, so this does not try to decide it. Instead it asks the
model for a *witness*: a short program whose output differs between the original
and the mutant. A witness is then executed against both versions and checked.

That inversion is the point. A claimed witness is either verified by running it
or discarded, so nothing here rests on the model being right. Survivors with a
verified witness are killable and the test suite genuinely missed them.
Survivors that resist several attempts are recorded as equivalence candidates,
which is a claim about our effort, not a proof, and the report says so.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from . import mutate
from .client import DEFAULT_MODEL, Capabilities, load_or_probe, make_client, request_kwargs
from .harness import PYTHON
from .prompts import WITNESS_PROMPT
from .trajectory import Trajectory

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "targets"


def _run(module: str, source: str, program: str, timeout: float = 10.0) -> tuple[str, str]:
    """Execute `program` against a given version of the module. Returns (stdout, error)."""
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        (work / f"{module}.py").write_text(source)
        (work / "witness.py").write_text(program)
        try:
            proc = subprocess.run([PYTHON, "witness.py"], cwd=work, capture_output=True,
                                  text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "", "TIMEOUT"
    err = ""
    if proc.returncode != 0:
        last = [l for l in (proc.stderr or "").strip().splitlines() if l.strip()]
        err = last[-1] if last else f"exit {proc.returncode}"
    return (proc.stdout or "").strip(), err


def check_witness(module: str, spec: dict, program: str) -> dict:
    """Run one candidate witness against the original and the mutant."""
    original = (TARGETS / f"{module}.py").read_text()
    mutated = mutate.apply_spec(original, spec)
    if mutated is None:
        return {"valid": False, "reason": "mutant does not apply"}
    out_a, err_a = _run(module, original, program)
    out_b, err_b = _run(module, mutated, program)
    if err_a and "TIMEOUT" not in err_a and not out_a:
        return {"valid": False, "reason": f"witness fails on the original: {err_a[:120]}"}
    differs = (out_a, err_a) != (out_b, err_b)
    return {
        "valid": differs,
        "original": {"stdout": out_a[:300], "error": err_a[:200]},
        "mutant": {"stdout": out_b[:300], "error": err_b[:200]},
    }


def triage_survivors(module: str, survivors: list[dict], manifest_mutants: dict,
                     attempts: int = 2, caps: Capabilities | None = None,
                     traj_path: Path | None = None) -> list[dict]:
    caps = caps or load_or_probe()
    api = make_client()
    source = (TARGETS / f"{module}.py").read_text()
    traj = Trajectory(traj_path, {"stage": "triage", "module": module, "model": DEFAULT_MODEL}) \
        if traj_path else None
    verdicts = []

    for survivor in survivors:
        spec = manifest_mutants[survivor["id"]]
        mutated = mutate.apply_spec(source, spec)
        history: list[str] = []
        verdict = {"id": survivor["id"], "op": spec["op"], "lineno": spec["lineno"],
                   "before": spec["before"], "after": spec["after"],
                   "killable": False, "witness": None, "attempts": 0}

        for attempt in range(attempts):
            prompt = WITNESS_PROMPT.format(
                module=module, source=source, mutated=mutated,
                before=spec["before"], after=spec["after"], lineno=spec["lineno"],
                history=("\n\nAlready tried and it did NOT distinguish them:\n"
                         + "\n---\n".join(history)) if history else "",
            )
            response = api.messages.create(
                model=DEFAULT_MODEL, max_tokens=4000,
                messages=[{"role": "user", "content": prompt}],
                **request_kwargs(caps),
            )
            if traj:
                traj.note_usage(response.usage)
            text = "".join(b.text for b in response.content if b.type == "text")
            program = text.strip()
            if program.startswith("```"):
                program = program.split("```")[1]
                program = program[len("python"):] if program.startswith("python") else program
                program = program.strip()
            verdict["attempts"] = attempt + 1
            result = check_witness(module, spec, program)
            if traj:
                traj.record("witness_attempt", {"mutant": survivor["id"], "attempt": attempt + 1,
                                                "program": program, "result": result})
            if result.get("valid"):
                verdict["killable"] = True
                verdict["witness"] = program
                verdict["evidence"] = result
                break
            history.append(program)

        verdicts.append(verdict)

    if traj:
        traj.record("final", traj.summary())
    return verdicts


def manifest_index() -> dict:
    from . import manifest as _m
    data = _m.load()
    return {m["id"]: m for mod in data["modules"].values() for m in mod["mutants"]}
