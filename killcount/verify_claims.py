"""Cross-check the numbers printed in README.md against the recorded run data.

Ground rule 9 asks that every claim be connected to the evidence submitted. This
makes that mechanical rather than a promise: it recomputes each headline figure
from runs/ and fails if the README says something the data does not support.

    make verify
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"


def load(tag: str) -> dict:
    out = {}
    for arm in ("baseline", "control", "agent", "agent_lineno", "baseline_no_spec_clause"):
        path = RUNS / tag / f"{arm}.json"
        if path.exists():
            out[arm] = json.loads(path.read_text())
    return out


def check(tag: str = "latest") -> int:
    d = load(tag)
    readme = (ROOT / "README.md").read_text()
    mods = sorted(d["baseline"])
    mean = lambda a: sum(d[a][m]["score"] for m in mods) / len(mods) * 100
    killed = lambda a: sum(d[a][m]["killed"] for m in mods)
    tests = lambda a: sum(d[a][m]["n_tests"] for m in mods) / len(mods)
    cost = lambda a: sum(d[a][m]["usage"]["cost_usd"] for m in mods)
    ratified = lambda a: sum(1 for m in ("pagination", "lru_ttl", "robots")
                             if d[a].get(m, {}).get("ratification", {}).get("verdict") == "ratified")

    claims = [("mean mutation score, " + a, f"{mean(a):.1f}") for a in d if a in
              ("baseline", "control", "agent", "agent_lineno")]
    claims += [("faults killed, " + a, str(killed(a))) for a in ("baseline", "control", "agent")]
    claims += [
        ("mean tests, baseline", f"{tests('baseline'):.1f}"),
        ("mean tests, agent", f"{tests('agent'):.1f}"),
        ("cost, agent", f"{cost('agent'):.2f}"),
        ("cost, agent_lineno", f"{cost('agent_lineno'):.2f}"),
    ]
    triage = RUNS / tag / "triage_agent.json"
    if triage.exists():
        t = json.loads(triage.read_text())
        claims.append(("equivalence candidates",
                       str(sum(1 for mod in t.values() for v in mod if not v["killable"]))))

    failures = 0
    for label, value in claims:
        present = value in readme
        print(f"  {'ok ' if present else 'MISSING '}{label:<34} {value}")
        if not present:
            failures += 1

    # the two claims that are about direction, not just a number
    if ratified("agent") >= ratified("agent_lineno"):
        print("  MISSING  the line-number arm should ratify more bugs than the diff arm")
        failures += 1
    else:
        print(f"  ok  line-number arm ratified {ratified('agent_lineno')} vs diff arm "
              f"{ratified('agent')}")
    if mean("agent_lineno") <= mean("agent"):
        print("  MISSING  the line-number arm should score higher than the diff arm")
        failures += 1
    else:
        print(f"  ok  line-number arm scored higher: {mean('agent_lineno'):.1f}% vs "
              f"{mean('agent'):.1f}%")

    from . import manifest
    drift = manifest.verify()
    if drift:
        print(f"  FAIL  manifest is stale for: {', '.join(drift)}")
        failures += 1
    else:
        print("  ok  target modules unchanged since the manifest was frozen")

    print(f"\n{len(claims) + 3 - failures}/{len(claims) + 3} checks passed")
    return failures


if __name__ == "__main__":
    sys.exit(1 if check(sys.argv[1] if len(sys.argv) > 1 else "latest") else 0)
