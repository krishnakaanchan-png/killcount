"""Dependency-free SVG charts for the README and the video.

No plotting library. Each output is a self-contained SVG carrying its own light
and dark palettes, so it renders in a README, a slide, or a browser with nothing
installed. Colours are categorical slots 1-3 of the reference palette, validated
for colour-vision-deficiency separation in both modes. Slot 3 sits slightly
under 3:1 contrast on the light surface, so every figure here ships alongside
the full results table, which is the documented relief.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
DOCS = ROOT / "docs"

STYLE = """
  .surface { fill: #fcfcfb; }
  .ink     { fill: #0b0b0b; }
  .ink-2   { fill: #52514e; }
  .grid    { stroke: #e3e2df; stroke-width: 1; }
  .axis    { stroke: #c9c8c4; stroke-width: 1; }
  .s1 { fill: #2a78d6; } .s2 { fill: #eb6834; } .s3 { fill: #1baf7a; }
  .trace { fill: none; stroke: #eb6834; stroke-width: 1; opacity: 0.22; }
  .mean-line { fill: none; stroke: #eb6834; stroke-width: 2; }
  @media (prefers-color-scheme: dark) {
    .surface { fill: #1a1a19; }
    .ink     { fill: #ffffff; }
    .ink-2   { fill: #c3c2b7; }
    .grid    { stroke: #33322f; }
    .axis    { stroke: #4a4945; }
    .s1 { fill: #3987e5; } .s2 { fill: #d95926; } .s3 { fill: #199e70; }
    .trace, .mean-line { stroke: #d95926; }
  }
  text { font-family: ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; }
"""

PAIR_GAP = 2
GROUP_GAP = 12
LEFT = 132
RIGHT = 52
TOP = 76
PLOT_W = 440


def _esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _bar(x: float, y: float, w: float, h: float, cls: str, r: float = 4.0) -> str:
    """Rounded only at the data end, square where it meets the baseline."""
    r = min(r, w, h / 2)
    if r <= 0.5:
        return f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"/>'
    x2 = x + w
    return (f'<path class="{cls}" d="M{x:.1f},{y:.1f} H{x2 - r:.1f} '
            f'A{r:.1f},{r:.1f} 0 0 1 {x2:.1f},{y + r:.1f} V{y + h - r:.1f} '
            f'A{r:.1f},{r:.1f} 0 0 1 {x2 - r:.1f},{y + h:.1f} H{x:.1f} Z"/>')


def _legend(labels, x: int, y: int) -> list[str]:
    out, cx = [], x
    for label, cls in zip(labels, ("s1", "s2", "s3")):
        out.append(f'<rect class="{cls}" x="{cx}" y="{y - 8}" width="10" height="10" rx="2"/>')
        out.append(f'<text class="ink-2" x="{cx + 15}" y="{y}" font-size="12">{_esc(label)}</text>')
        cx += 24 + int(len(label) * 6.6)
    return out


def grouped_bars(rows, title: str, subtitle: str, labels, label_all: bool = False) -> str:
    """Horizontal grouped bars. `rows` is (category, [one value per series])."""
    n = len(labels)
    bar_h = 10 if n == 1 else (9 if n == 2 else 7)
    group_h = bar_h * n + PAIR_GAP * (n - 1)
    height = TOP + len(rows) * (group_h + GROUP_GAP) + 34
    width = LEFT + PLOT_W + RIGHT
    px = lambda v: LEFT + (max(0.0, min(100.0, v)) / 100.0) * PLOT_W

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{_esc(title)}">',
        f"<style>{STYLE}</style>",
        f'<rect class="surface" x="0" y="0" width="{width}" height="{height}"/>',
        f'<text class="ink" x="{LEFT}" y="24" font-size="14" font-weight="600">{_esc(title)}</text>',
        f'<text class="ink-2" x="{LEFT}" y="41" font-size="11.5">{_esc(subtitle)}</text>',
    ]
    if n > 1:
        parts += _legend(labels, LEFT, height - 12)

    plot_bottom = TOP + len(rows) * (group_h + GROUP_GAP) - GROUP_GAP + 4
    for tick in range(0, 101, 20):
        x = px(tick)
        parts.append(f'<line class="grid" x1="{x:.1f}" y1="{TOP - 8}" x2="{x:.1f}" y2="{plot_bottom}"/>')
        parts.append(f'<text class="ink-2" x="{x:.1f}" y="{TOP - 14}" font-size="10.5" '
                     f'text-anchor="middle">{tick}%</text>')
    parts.append(f'<line class="axis" x1="{LEFT}" y1="{TOP - 8}" x2="{LEFT}" y2="{plot_bottom}"/>')

    y = TOP
    for idx, (name, values) in enumerate(rows):
        is_last = idx == len(rows) - 1
        bold = "600" if (is_last and not label_all) or label_all else "400"
        parts.append(f'<text class="ink" x="{LEFT - 10}" y="{y + group_h / 2 + 4:.1f}" '
                     f'font-size="11.5" text-anchor="end" font-weight="{bold}">{_esc(name)}</text>')
        for i, value in enumerate(values):
            top = y + i * (bar_h + PAIR_GAP)
            parts.append(_bar(LEFT, top, max(1.0, px(value) - LEFT), bar_h, f"s{i + 1}"))
            if label_all or is_last:
                parts.append(f'<text class="ink" x="{px(value) + 6:.1f}" y="{top + bar_h - 0.5:.1f}" '
                             f'font-size="10.5" font-weight="600">{value:.1f}%</text>')
        y += group_h + GROUP_GAP

    parts.append("</svg>")
    return "\n".join(parts)


def improvement_curve(points, per_module, title: str, subtitle: str) -> str:
    width, height = 602, 300
    left, right, top, bottom = 56, 24, 74, 46
    max_x = max((x for x, _ in points), default=1) or 1
    px = lambda x: left + (x - 1) / max(1, max_x - 1) * (width - left - right)
    py = lambda v: height - bottom - (max(0.0, min(100.0, v)) / 100.0) * (height - top - bottom)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{_esc(title)}">',
        f"<style>{STYLE}</style>",
        f'<rect class="surface" x="0" y="0" width="{width}" height="{height}"/>',
        f'<text class="ink" x="{left}" y="26" font-size="14" font-weight="600">{_esc(title)}</text>',
        f'<text class="ink-2" x="{left}" y="43" font-size="11.5">{_esc(subtitle)}</text>',
    ]
    for tick in range(0, 101, 25):
        y = py(tick)
        parts.append(f'<line class="grid" x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}"/>')
        parts.append(f'<text class="ink-2" x="{left - 8}" y="{y + 4:.1f}" font-size="10.5" '
                     f'text-anchor="end">{tick}%</text>')
    for x in range(1, max_x + 1):
        parts.append(f'<text class="ink-2" x="{px(x):.1f}" y="{height - bottom + 18:.1f}" '
                     f'font-size="10.5" text-anchor="middle">{x}</text>')
    parts.append(f'<text class="ink-2" x="{(left + width - right) / 2:.1f}" y="{height - 10}" '
                 f'font-size="11" text-anchor="middle">submission number</text>')

    for trace in per_module:
        if len(trace) > 1:
            d = " ".join(f"{'M' if i == 0 else 'L'}{px(x):.1f},{py(v):.1f}"
                         for i, (x, v) in enumerate(trace))
            parts.append(f'<path class="trace" d="{d}"/>')
    if len(points) > 1:
        d = " ".join(f"{'M' if i == 0 else 'L'}{px(x):.1f},{py(v):.1f}"
                     for i, (x, v) in enumerate(points))
        parts.append(f'<path class="mean-line" d="{d}"/>')
    for x, v in points:
        parts.append(f'<circle class="s2" cx="{px(x):.1f}" cy="{py(v):.1f}" r="4.5"/>')
    if points:
        fx, fv = points[0]; lx, lv = points[-1]
        parts.append(f'<text class="ink" x="{px(fx) + 10:.1f}" y="{py(fv) + 4:.1f}" font-size="11" '
                     f'font-weight="600">{fv:.1f}%</text>')
        parts.append(f'<text class="ink" x="{px(lx) - 10:.1f}" y="{py(lv) - 10:.1f}" font-size="11" '
                     f'font-weight="600" text-anchor="end">{lv:.1f}%</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def curve_from_trajectories(tag: str = "latest") -> tuple[list, list]:
    traj_dir = ROOT / "trajectories" / tag / "agent"
    per_module, by_submission = [], {}
    if not traj_dir.exists():
        return [], []
    for path in sorted(traj_dir.glob("*.jsonl")):
        trace = []
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            data = row.get("data") or {}
            if row.get("type") == "tool_result" and data.get("name") == "submit_tests":
                n, score = data.get("submission"), data.get("score")
                # a suite that does not run has no mutation score - excluding these
                # keeps the curve about test quality rather than about syntax errors
                if not data.get("clean_pass", True):
                    continue
                if n is not None and score is not None:
                    trace.append((n, score * 100))
                    by_submission.setdefault(n, []).append(score * 100)
        if trace:
            per_module.append(trace)
    return [(n, _mean(v)) for n, v in sorted(by_submission.items())], per_module


NAMES = {"baseline": "one prompt", "control": "6 tries, no oracle", "agent": "mutation guided agent"}


def build(tag: str = "latest") -> list[Path]:
    arms = {}
    for arm in ("baseline", "control", "agent"):
        path = RUNS / tag / f"{arm}.json"
        if path.exists():
            arms[arm] = json.loads(path.read_text())
    order = [a for a in ("baseline", "control", "agent") if a in arms]
    modules = sorted(m for m in arms["baseline"] if all("error" not in arms[a].get(m, {}) for a in order))
    DOCS.mkdir(exist_ok=True)
    written = []
    avg = lambda arm, key="score", scale=100: _mean([arms[arm][m][key] * (scale if key == "score" else 1)
                                                     for m in modules])

    rows = [(m, [arms[a][m]["score"] * 100 for a in order]) for m in modules]
    rows.append(("mean", [avg(a) for a in order]))
    total = sum(arms["agent"][m]["total"] for m in modules)
    written.append(_write(DOCS / "mutation_by_module.svg", grouped_bars(
        rows, "Mutation score by module",
        f"Share of {total} injected faults detected. Higher is better.",
        [NAMES[a] for a in order])))

    if "control" in arms:
        written.append(_write(DOCS / "gain_attribution.svg", grouped_bars(
            [("one prompt", [avg("baseline")]),
             ("6 tries, no oracle", [avg("control")]),
             ("6 tries, with oracle", [avg("agent")])],
            "Where the gain comes from",
            "Iteration on its own buys nothing. The feedback signal is the whole effect.",
            ["mean mutation score"], label_all=True)))

    written.append(_write(DOCS / "coverage_vs_mutation.svg", grouped_bars(
        [(NAMES[a], [_mean([arms[a][m]["line_coverage"] for m in modules]), avg(a)])
         for a in order if a != "control"],
        "What coverage tells you, and what it hides",
        "Same suites, two measures. Coverage cannot separate them; the fault oracle can.",
        ["line coverage", "mutation score"], label_all=True)))

    # No improvement-curve figure. Most modules converge in two submissions, so
    # the later points average over one or two modules and a line through them
    # reads as a trend that the data does not contain. The convergence numbers
    # are reported as text in the README instead.
    return written


def _write(path: Path, svg: str) -> Path:
    path.write_text(svg)
    return path


if __name__ == "__main__":
    import sys
    for path in build(sys.argv[1] if len(sys.argv) > 1 else "latest"):
        print("wrote", path)
