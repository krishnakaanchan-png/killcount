"""Run one or both arms across the target corpus and record everything."""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

from . import generate, manifest, ratification
from .client import load_or_probe

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"


def run_arm(arm: str, modules: list[str], budget: int, tag: str, caps=None) -> dict:
    caps = caps or load_or_probe()
    out_dir = RUNS / tag / arm
    (out_dir / "suites").mkdir(parents=True, exist_ok=True)
    rows = {}
    for i, module in enumerate(modules, 1):
        source = (manifest.TARGETS / f"{module}.py").read_text()
        traj_path = ROOT / "trajectories" / tag / arm / f"{module}.jsonl"
        print(f"[{i}/{len(modules)}] {arm:<8} {module:<14} ", end="", flush=True)
        try:
            if arm == "baseline":
                suite, result, traj = generate.run_baseline(module, source, traj_path, caps=caps)
            elif arm == "baseline_no_spec_clause":
                suite, result, traj = generate.run_baseline(module, source, traj_path, caps=caps,
                                                            spec_clause=False)
            elif arm == "agent_lineno":
                suite, result, traj = generate.run_agent_lineno(module, source, traj_path,
                                                                budget=budget, caps=caps)
            elif arm == "control":
                suite, result, traj = generate.run_control(module, source, traj_path, budget=budget, caps=caps)
            else:
                suite, result, traj = generate.run_agent(module, source, traj_path, budget=budget, caps=caps)
        except Exception as exc:
            print(f"ERROR {type(exc).__name__}: {exc}")
            traceback.print_exc(file=sys.stderr)
            rows[module] = {"error": f"{type(exc).__name__}: {exc}"}
            continue

        (out_dir / "suites" / f"test_{module}.py").write_text(suite)
        row = result.to_dict()
        row["usage"] = traj.summary()
        if module in ratification.BUGGY_MODULES and suite:
            row["ratification"] = ratification.classify(module, suite)
        rows[module] = row
        rat = row.get("ratification", {}).get("verdict", "-")
        print(f"score {result.score:6.1%}  cov {result.line_coverage:5.1f}%  "
              f"tests {result.n_tests:>3}  ${traj.cost_usd():.3f}  {rat}")

    (RUNS / tag / f"{arm}.json").write_text(json.dumps(rows, indent=1))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the killcount evaluation.")
    ap.add_argument("--arm", choices=["baseline", "agent", "control", "baseline_no_spec_clause", "agent_lineno", "both", "all"], default="both")
    ap.add_argument("--modules", nargs="*", default=None, help="default: every target module")
    ap.add_argument("--budget", type=int, default=6, help="agent submission budget per module")
    ap.add_argument("--tag", default="latest", help="output directory under runs/")
    ap.add_argument("--reprobe", action="store_true", help="re-run the endpoint capability probe")
    args = ap.parse_args()

    drift = manifest.verify()
    if drift:
        sys.exit(f"manifest is stale for: {', '.join(drift)}. Re-freeze deliberately, "
                 f"not as a side effect: python -m killcount.manifest")

    modules = args.modules or manifest.target_modules()
    caps = load_or_probe(refresh=args.reprobe)
    if not caps.basic:
        sys.exit("endpoint probe failed - see notes above. Check KILLCOUNT_BASE_URL / "
                 "KILLCOUNT_API_KEY and the model name.")
    (RUNS / args.tag).mkdir(parents=True, exist_ok=True)
    (RUNS / args.tag / "capabilities.json").write_text(json.dumps(caps.to_dict(), indent=1))

    arms = {"both": ["baseline", "agent"],
            "all": ["baseline", "control", "agent"]}.get(args.arm, [args.arm])
    for arm in arms:
        run_arm(arm, modules, args.budget, args.tag, caps=caps)
    print(f"\nwrote runs/{args.tag}/ and trajectories/{args.tag}/")


if __name__ == "__main__":
    sys.exit("Use python -m testguard generate PROJECT.json --allow-code-upload. Legacy results are preserved read-only.")
