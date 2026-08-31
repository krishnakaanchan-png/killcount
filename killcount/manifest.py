"""Freeze the mutant set for the target corpus.

The manifest is generated once and committed. Every later evaluation reads it
rather than regenerating, so the denominator of the mutation score cannot drift
between runs or between machines. A module whose source hash no longer matches
the manifest makes the harness refuse to run.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import mutate

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "targets"
MANIFEST = ROOT / "eval" / "manifest.json"


def target_modules() -> list[str]:
    return sorted(p.stem for p in TARGETS.glob("*.py") if not p.stem.startswith("_"))


def _is_trivial(module: str, mutated: str) -> bool:
    """True if the mutant breaks at import time - any test at all would kill it."""
    ns: dict = {"__name__": f"_mut_{module}"}
    try:
        exec(compile(mutated, f"<{module}>", "exec"), ns)
    except Exception:
        return True
    return False


def build() -> dict:
    modules = {}
    for name in target_modules():
        source = (TARGETS / f"{name}.py").read_text()
        specs = mutate.generate(name, source)
        entries = []
        for spec in specs:
            mutated = mutate.apply(source, spec.node_index, spec.op, spec.variant)
            if mutated is None:
                continue
            row = spec.to_dict()
            row["trivial"] = _is_trivial(name, mutated)
            row["equivalent"] = False
            entries.append(row)
        modules[name] = {
            "source_sha": mutate.source_hash(source),
            "mutants": entries,
            "viable": sum(1 for e in entries if not e["trivial"]),
        }
    return {"version": 1, "modules": modules}


def load() -> dict:
    return json.loads(MANIFEST.read_text())


def verify() -> list[str]:
    """Return a list of modules whose source no longer matches the manifest."""
    data = load()
    drift = []
    for name, entry in data["modules"].items():
        source = (TARGETS / f"{name}.py").read_text()
        if mutate.source_hash(source) != entry["source_sha"]:
            drift.append(name)
    return drift


if __name__ == "__main__":
    data = build()
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps(data, indent=1))
    total = sum(len(m["mutants"]) for m in data["modules"].values())
    viable = sum(m["viable"] for m in data["modules"].values())
    print(f"{'module':<16} {'mutants':>8} {'viable':>8}")
    for name, m in sorted(data["modules"].items()):
        print(f"{name:<16} {len(m['mutants']):>8} {m['viable']:>8}")
    print(f"{'TOTAL':<16} {total:>8} {viable:>8}")
