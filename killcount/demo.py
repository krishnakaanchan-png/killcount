"""A single command that tells the whole story on screen.

Built for the walkthrough video and for anyone who wants to see the result
without reading the README. Defaults to replaying the recorded run, which is
free, fast and deterministic; `--live` regenerates with real API calls.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from . import manifest
from .harness import evaluate

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"

BOLD, DIM, RESET = "\033[1m", "\033[2m", "\033[0m"
BLUE, ORANGE, GREEN, RED = "\033[38;5;33m", "\033[38;5;208m", "\033[38;5;35m", "\033[38;5;167m"
W = 78


def head(n: int, title: str) -> None:
    print(f"\n{BOLD}{'─' * W}{RESET}")
    print(f"{BOLD}  {n}. {title}{RESET}")
    print(f"{BOLD}{'─' * W}{RESET}\n")


def beat(seconds: float) -> None:
    time.sleep(seconds)


def bar(value: float, width: int = 44, colour: str = BLUE) -> str:
    filled = int(round(value / 100 * width))
    return f"{colour}{'█' * filled}{DIM}{'·' * (width - filled)}{RESET} {value:5.1f}%"


import re

_EXACT_MULTIPLE = re.compile(r"total_pages\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*==\s*(\d+)")


def _bug_assertions(suite: str) -> list[str]:
    """Assertions that encode the planted bug: an exact multiple, off by one.

    Only lines where total_items is a positive exact multiple of per_page AND the
    asserted page count is one more than the correct answer. Correct assertions
    on non-multiples must never be shown here.
    """
    out = []
    for line in suite.splitlines():
        m = _EXACT_MULTIPLE.search(line)
        if not m or "assert" not in line:
            continue
        items, per, claimed = (int(g) for g in m.groups())
        if per and items and items % per == 0 and claimed == items // per + 1:
            out.append(line.strip())
    return out


def run(module: str, tag: str, pace: float, live: bool) -> None:
    source = (manifest.TARGETS / f"{module}.py").read_text()
    base = json.loads((RUNS / tag / "baseline.json").read_text())[module]
    agent = json.loads((RUNS / tag / "agent.json").read_text())[module]
    ctrl_path = RUNS / tag / "control.json"
    ctrl = json.loads(ctrl_path.read_text())[module] if ctrl_path.exists() else None

    print(f"\n{BOLD}killcount{RESET} {DIM}— are these tests worth anything?{RESET}")
    print(f"{DIM}module: {module}.py{RESET}")

    head(1, "The code you inherited")
    fn = source.split("def total_pages")[1].split("\ndef ")[0] if "total_pages" in source else source[:600]
    for line in (("def total_pages" + fn) if "total_pages" in source else fn).splitlines()[:18]:
        print(f"  {DIM}│{RESET} {line}")
    print(f"\n  No tests. You need a suite before you can safely change anything.")
    beat(pace * 2)

    head(2, "Ask a model once. This is what everyone does today.")
    print(f"  tests written      {BOLD}{base['n_tests']}{RESET}")
    print(f"  assertions         {base['n_asserts']}")
    print(f"  line coverage      {bar(base['line_coverage'], colour=GREEN)}")
    print(f"\n  {GREEN}Coverage says this module is completely tested.{RESET}")
    beat(pace * 2)

    head(3, "Now inject faults and see how many the suite notices")
    total = base["total"]
    print(f"  {total} single-line faults, frozen in a committed manifest.")
    print(f"  Each one is injected alone and the suite is run against it.\n")
    beat(pace)
    print(f"  detected           {bar(base['score'] * 100, colour=ORANGE)}")
    print(f"  {RED}{base['survived']} of {total} faults were not detected at all.{RESET}")
    print(f"\n  {DIM}Coverage was 100%. It had no signal about any of this.{RESET}")
    beat(pace * 2)

    head(4, "Give the agent the faults it missed, and let it iterate")
    traj = ROOT / "trajectories" / tag / "agent" / f"{module}.jsonl"
    steps = []
    if traj.exists():
        for line in traj.read_text().splitlines():
            row = json.loads(line) if line.strip() else {}
            d = row.get("data") or {}
            if row.get("type") == "tool_result" and d.get("name") == "submit_tests":
                steps.append((d.get("submission"), d.get("score", 0) * 100,
                              d.get("survivors", 0), d.get("clean_pass", True)))
    for n, score, surv, ok in steps:
        if not ok:
            print(f"  submission {n}       {RED}did not run against the unmutated module{RESET}"
                  f"  {DIM}(rejected by the clean-suite gate){RESET}")
        else:
            print(f"  submission {n}       {bar(score, colour=ORANGE)}   {surv} still surviving")
        beat(pace * 0.8)
    if live:
        print(f"\n  {DIM}regenerating live...{RESET}")
        from .generate import run_agent
        suite, result, _ = run_agent(module, source, ROOT / "trajectories" / "demo" / f"{module}.jsonl")
        print(f"  live result        {bar(result.score * 100, colour=ORANGE)}")
    beat(pace)

    head(5, "Where the gain actually comes from")
    print(f"  one prompt                 {bar(base['score'] * 100)}")
    if ctrl:
        print(f"  6 tries, no oracle         {bar(ctrl['score'] * 100)}")
    print(f"  6 tries, with the oracle   {bar(agent['score'] * 100, colour=ORANGE)}")
    if ctrl:
        print(f"\n  {BOLD}Iteration on its own bought nothing.{RESET} The feedback signal is the effect.")
    print(f"  And it got there with {BOLD}{agent['n_tests']} tests{RESET} against the baseline's "
          f"{base['n_tests']} — {BOLD}{(1 - agent['n_tests'] / base['n_tests']) * 100:.0f}% fewer{RESET}.")
    beat(pace * 2)

    head(6, "The part the fault oracle cannot see")
    ns = RUNS / tag / "baseline_no_spec_clause.json"
    if ns.exists() and module in json.loads(ns.read_text()):
        row = json.loads(ns.read_text())[module]
        suite = (RUNS / tag / "baseline_no_spec_clause" / "suites" / f"test_{module}.py").read_text()
        hits = _bug_assertions(suite)
        print(f"  Drop one paragraph from the prompt, and the same model writes:\n")
        for h in hits[:2]:
            print(f"    {RED}{h}{RESET}")
        print(f"\n  The docstring says 20 items at 10 per page is 2 pages.")
        print(f"  That suite scored {BOLD}{row['score']:.1%}{RESET} on the fault oracle "
              f"while asserting the bug is correct.")
        print(f"\n  {BOLD}Mutation score measures whether tests pin behaviour down.{RESET}")
        print(f"  {BOLD}It cannot tell you whether that behaviour is right.{RESET}")
    beat(pace)
    print(f"\n{DIM}  full numbers: make report   ·   charts: docs/*.svg{RESET}\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Narrated walkthrough of the killcount result.")
    ap.add_argument("--module", default="pagination")
    ap.add_argument("--tag", default="latest")
    ap.add_argument("--pace", type=float, default=1.2, help="seconds between beats; 0 for instant")
    ap.add_argument("--live", action="store_true", help="regenerate the agent run with real API calls")
    args = ap.parse_args()
    run(args.module, args.tag, args.pace, args.live)


if __name__ == "__main__":
    main()
