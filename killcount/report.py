"""Render the results tables from recorded run data."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
ARMS = ("baseline", "control", "agent_lineno", "agent")
NAMES = {"baseline": "one prompt", "control": "6 tries, no oracle",
         "agent_lineno": "line numbers only", "agent": "agent"}


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def render(tag: str = "latest") -> str:
    data = {}
    for arm in ARMS:
        path = RUNS / tag / f"{arm}.json"
        if path.exists():
            data[arm] = json.loads(path.read_text())
    if "baseline" not in data:
        return f"no results under runs/{tag}/"
    order = [a for a in ARMS if a in data]
    modules = sorted(m for m in data["baseline"] if all("error" not in data[a].get(m, {}) for a in order))
    avg = lambda a: _mean([data[a][m]["score"] * 100 for m in modules])
    pooled = lambda a: (sum(data[a][m]["killed"] for m in modules)
                        / max(1, sum(data[a][m]["total"] for m in modules)) * 100)

    out = ["## Mutation score by module", ""]
    out.append("| Module | Mutants | " + " | ".join(NAMES[a] for a in order) + " | oracle gain |")
    out.append("|---|---:|" + "---:|" * (len(order) + 1))
    for m in modules:
        cells = " | ".join(f"{data[a][m]['score']:.1%}" for a in order)
        gain = (data["agent"][m]["score"] - data["control"][m]["score"]) * 100 if "control" in data else 0
        out.append(f"| `{m}` | {data['agent'][m]['total']} | {cells} | {gain:+.1f} pp |")
    cells = " | ".join(f"**{avg(a):.1f}%**" for a in order)
    total_gain = avg("agent") - avg("control") if "control" in data else 0
    out.append(f"| **mean** | {sum(data['agent'][m]['total'] for m in modules)} | {cells} | "
               f"**{total_gain:+.1f} pp** |")

    out += ["", "## Attribution", ""]
    if "control" in data:
        out += [
            "| Arm | What it gets | Mean mutation score |",
            "|---|---|---:|",
            f"| baseline | one prompt, no tools | {avg('baseline'):.1f}% |",
            f"| control | six submissions, pass/fail feedback only | {avg('control'):.1f}% |",
            f"| agent | six submissions, surviving faults fed back | {avg('agent'):.1f}% |",
            "",
            "",
            "Aggregated two ways, because module sizes differ (34 to 106 mutants):",
            "",
            "| | " + " | ".join(NAMES[a] for a in order) + " |",
            "|---|" + "---:|" * len(order),
            "| Mean of per module scores | " + " | ".join(f"{avg(a):.1f}%" for a in order) + " |",
            "| All faults pooled | " + " | ".join(f"{pooled(a):.1f}%" for a in order) + " |",
            "",
            f"Iteration alone: **{avg('control') - avg('baseline'):+.1f} pp** unweighted, "
            f"**{pooled('control') - pooled('baseline'):+.1f} pp** pooled.",
            f"The oracle: **{avg('agent') - avg('control'):+.1f} pp** unweighted, "
            f"**{pooled('agent') - pooled('control'):+.1f} pp** pooled.",
        ]

    out += ["", "## Secondary measures", "",
            "| Measure | " + " | ".join(NAMES[a] for a in order) + " |",
            "|---|" + "---:|" * len(order)]
    def cell(arm: str, key: str, fmt: str) -> str:
        if key == "line_coverage" and arm == "control":
            return "not measured"
        return fmt.format(_mean([data[arm][m][key] for m in modules]))

    for label, key, fmt in (("Line coverage", "line_coverage", "{:.1f}%"),
                            ("Tests written", "n_tests", "{:.1f}"),
                            ("Assertions", "n_asserts", "{:.1f}"),
                            ("Tests with no assertion", "tests_without_assert", "{:.1f}")):
        out.append(f"| {label} | " + " | ".join(cell(a, key, fmt) for a in order) + " |")
    cost = " | ".join(f"${sum(data[a][m]['usage']['cost_usd'] for m in modules):.2f}" for a in order)
    out.append(f"| Total cost, 12 modules | {cost} |")

    out += ["", "## Bug ratification by arm", "",
            "The arm that scored highest is the arm that wrote the bugs in.", "",
            "| Arm | Mean score | Bugs ratified | Cost |", "|---|---:|---:|---:|"]
    for a in order:
        rat = sum(1 for m in ("pagination", "lru_ttl", "robots")
                  if data[a].get(m, {}).get("ratification", {}).get("verdict") == "ratified")
        c = sum(data[a][m]["usage"]["cost_usd"] for m in modules)
        out.append(f"| {NAMES[a]} | {avg(a):.1f}% | {rat} of 3 | ${c:.2f} |")

    nospec = RUNS / tag / "baseline_no_spec_clause.json"
    if nospec.exists():
        ns = json.loads(nospec.read_text())
        out += ["", "## Bug ratification", "",
                "| Module | with the contradiction clause | without it |", "|---|---|---|"]
        for m in sorted(ns):
            out.append(f"| `{m}` | {data['baseline'][m]['ratification']['verdict']} | "
                       f"{ns[m]['ratification']['verdict']} |")
    return "\n".join(out)


if __name__ == "__main__":
    print(render(sys.argv[1] if len(sys.argv) > 1 else "latest"))
