"""Triage every surviving mutant into killable-but-missed versus equivalent."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import triage
from .client import load_or_probe

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="agent")
    ap.add_argument("--tag", default="latest")
    ap.add_argument("--attempts", type=int, default=2)
    args = ap.parse_args()

    caps = load_or_probe()
    data = json.loads((RUNS / args.tag / f"{args.arm}.json").read_text())
    index = triage.manifest_index()
    out = {}
    tot_killable = tot_equiv = 0

    for module in sorted(data):
        survivors = data[module].get("survivors", [])
        if not survivors:
            continue
        traj = ROOT / "trajectories" / args.tag / "triage" / f"{module}.jsonl"
        verdicts = triage.triage_survivors(module, survivors, index,
                                           attempts=args.attempts, caps=caps, traj_path=traj)
        killable = sum(1 for v in verdicts if v["killable"])
        equiv = len(verdicts) - killable
        tot_killable += killable
        tot_equiv += equiv
        out[module] = verdicts
        print(f"{module:<14} survivors {len(verdicts):>2}  killable {killable:>2}  "
              f"equivalence candidates {equiv:>2}")

    dest = RUNS / args.tag / f"triage_{args.arm}.json"
    dest.write_text(json.dumps(out, indent=1))
    print(f"\ntotal: {tot_killable} killable, {tot_equiv} equivalence candidates")
    print(f"wrote {dest}")


if __name__ == "__main__":
    raise SystemExit("Use TestGuard's investigate_survivor Copilot tool for sandboxed witness checks.")
