"""1920x1080 slide renderer.

Rendered by cairosvg, which supports gradients and opacity but not SVG filters,
so depth comes from layered gradient fills rather than blurs. Content is real:
code excerpts, mutations and witnesses are copied from the recorded run.
"""
from __future__ import annotations

W, H = 1920, 1080
BG, CARD, LINE = "#0c0c0b", "#161614", "#2a2926"
INK, DIM, MUTE = "#f7f7f4", "#8d8b83", "#605e58"
BLUE, ORANGE, RED, GREEN, PURPLE = "#4a90e8", "#f0762f", "#e8574f", "#3fb984", "#b07cd6"
FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"
MONO = "Menlo, Courier New, monospace"
M, X1 = 128, 1792
COLW, GAP = 800, 64
BAND_Y, BAND_H = 264, 620


def _esc(t) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fit(text, ideal, room=X1 - M, ratio=0.58) -> int:
    need = len(str(text)) * ideal * ratio
    return ideal if need <= room else max(30, int(room / (len(str(text)) * ratio)))


def T(x, y, s, size=32, fill=INK, weight="400", font=FONT, anchor="start", op=1.0) -> str:
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}" opacity="{op}">{_esc(s)}</text>')


def _defs() -> str:
    return f"""<defs>
<radialGradient id="bloom" cx="0.8" cy="0.1" r="0.9">
 <stop offset="0%" stop-color="{ORANGE}" stop-opacity="0.17"/>
 <stop offset="50%" stop-color="{ORANGE}" stop-opacity="0.04"/>
 <stop offset="100%" stop-color="{BG}" stop-opacity="0"/></radialGradient>
<radialGradient id="bloom2" cx="0.04" cy="0.96" r="0.7">
 <stop offset="0%" stop-color="{BLUE}" stop-opacity="0.13"/>
 <stop offset="100%" stop-color="{BG}" stop-opacity="0"/></radialGradient>
<linearGradient id="cardg" x1="0" y1="0" x2="0" y2="1">
 <stop offset="0%" stop-color="#1b1a17"/><stop offset="100%" stop-color="#131311"/></linearGradient>
<linearGradient id="orangeg" x1="0" y1="0" x2="1" y2="0">
 <stop offset="0%" stop-color="#e8632a"/><stop offset="100%" stop-color="#f5924f"/></linearGradient>
<linearGradient id="blueg" x1="0" y1="0" x2="1" y2="0">
 <stop offset="0%" stop-color="#3b7fd4"/><stop offset="100%" stop-color="#5a9df0"/></linearGradient>
<linearGradient id="redg" x1="0" y1="0" x2="1" y2="0">
 <stop offset="0%" stop-color="#d8443c"/><stop offset="100%" stop-color="#f0736b"/></linearGradient>
<linearGradient id="rule" x1="0" y1="0" x2="1" y2="0">
 <stop offset="0%" stop-color="{ORANGE}"/><stop offset="100%" stop-color="{ORANGE}" stop-opacity="0"/></linearGradient>
<marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
 <path d="M0,1 L9,5 L0,9 z" fill="{MUTE}"/></marker>
</defs>"""


def _bg() -> list[str]:
    g = [f'<line x1="{x}" y1="0" x2="{x}" y2="{H}" stroke="#fff" stroke-opacity="0.013"/>'
         for x in range(0, W, 64)]
    g += [f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="#fff" stroke-opacity="0.013"/>'
          for y in range(0, H, 64)]
    return [f'<rect width="{W}" height="{H}" fill="{BG}"/>', "".join(g),
            f'<rect width="{W}" height="{H}" fill="url(#bloom)"/>',
            f'<rect width="{W}" height="{H}" fill="url(#bloom2)"/>']


def _chrome(i, n, kicker) -> list[str]:
    p = [f'<line x1="{M}" y1="{H - 92}" x2="{X1}" y2="{H - 92}" stroke="{LINE}"/>',
         T(M, H - 52, "killcount", 21, MUTE, "600"),
         T(M + 112, H - 52, kicker, 21, MUTE, font=MONO)]
    for k in range(n):
        x = X1 - (n - 1 - k) * 22
        on = k == i
        p.append(f'<rect x="{x - 8}" y="{H - 62}" width="{14 if on else 6}" height="6" rx="3" '
                 f'fill="{ORANGE if on else LINE}"/>')
    return p


def _eyebrow(x, y, text, colour=ORANGE) -> list[str]:
    return [f'<rect x="{x}" y="{y - 13}" width="5" height="17" rx="2.5" fill="{colour}"/>',
            T(x + 16, y, str(text).upper(), 20, colour, "700", font=MONO)]


def _head(eyebrow, title) -> list[str]:
    p = _bg() + _eyebrow(M, 148, eyebrow)
    p.append(T(M, 210, title, _fit(title, 58), INK, "700"))
    return p


def _card(x, y, w, h, r=18, stroke=LINE, fill="url(#cardg)") -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.5"/>')


def _panel(x, y, w, h, label=None, accent=None) -> list[str]:
    p = [_card(x, y, w, h)]
    if accent:
        p.append(f'<rect x="{x}" y="{y}" width="{w}" height="4" rx="2" fill="{accent}"/>')
    if label:
        p.append(T(x + 26, y + 44, label.upper(), 19, MUTE, "700", font=MONO))
    return p


def _code(x, y, w, lines, size=25, lead=38, numbers=True, pad=26) -> list[str]:
    """lines: list of (text, colour) or plain strings."""
    p = []
    for i, ln in enumerate(lines):
        text, col = ln if isinstance(ln, tuple) else (ln, "#d8d7d2")
        yy = y + i * lead
        if numbers:
            p.append(T(x + pad, yy, str(i + 1), size - 6, "#4a4944", font=MONO))
        p.append(T(x + pad + (34 if numbers else 0), yy,
                   text, _fit(text, size, w - pad * 2 - 46, 0.66), col, font=MONO))
    return p


def _flowbox(x, y, w, h, title, sub=None, accent=BLUE, mono=False) -> list[str]:
    p = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#191816" '
         f'stroke="{accent}" stroke-width="1.5" stroke-opacity="0.55"/>']
    ty = y + (h / 2 + 9) if not sub else y + h / 2 - 6
    p.append(T(x + w / 2, ty, title, 26 if not mono else 24, INK, "600",
               font=MONO if mono else FONT, anchor="middle"))
    if sub:
        p.append(T(x + w / 2, y + h / 2 + 30, sub, 21, DIM, anchor="middle", font=FONT))
    return p


def _arrow(x1, y, x2) -> str:
    return (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{MUTE}" stroke-width="2" '
            f'marker-end="url(#ar)"/>')


def _bars(x, y, w, rows, lw=250, bh=44, gap=26) -> list[str]:
    p, bx = [], x + lw
    bw = w - lw - 110
    for i, (label, val, hero) in enumerate(rows):
        yy = y + i * (bh + gap)
        p.append(T(bx - 22, yy + bh - 12, label, 27, INK if hero else DIM,
                   "600" if hero else "400", anchor="end"))
        p.append(f'<rect x="{bx}" y="{yy}" width="{bw}" height="{bh}" rx="8" fill="#211f1c"/>')
        p.append(f'<rect x="{bx}" y="{yy}" width="{int(bw * val / 100)}" height="{bh}" rx="8" '
                 f'fill="url(#{"orangeg" if hero else "blueg"})"/>')
        p.append(T(bx + bw + 20, yy + bh - 12, f"{val}%", 30, INK if hero else DIM, "700"))
    return p


def _stack(x, y, w, h, segs) -> list[str]:
    """segs: (label, value, colour). One bar, proportional segments, labelled below."""
    total = sum(s[1] for s in segs)
    p, cx = [], x
    for label, val, col in segs:
        sw = w * val / total
        p.append(f'<rect x="{cx}" y="{y}" width="{max(2, sw - 3)}" height="{h}" rx="6" fill="{col}"/>')
        p.append(T(cx, y + h + 38, str(val), 34, col, "700"))
        p.append(T(cx, y + h + 66, label, 20, DIM))
        cx += sw
    return p


def _table(x, y, w, headers, rows, hero=None, colx=None) -> list[str]:
    colx = colx or [0, int(w * 0.46), int(w * 0.66), int(w * 0.86)]
    p = [T(x + 26 + c, y, h.upper(), 18, MUTE, "700", font=MONO) for c, h in zip(colx, headers)]
    p.append(f'<line x1="{x + 20}" y1="{y + 20}" x2="{x + w - 20}" y2="{y + 20}" stroke="{LINE}"/>')
    yy = y + 68
    for i, row in enumerate(rows):
        is_hero = hero is not None and i == hero
        if is_hero:
            p.append(f'<rect x="{x + 14}" y="{yy - 34}" width="{w - 28}" height="54" rx="10" '
                     f'fill="{RED}" opacity="0.10"/>')
        col = RED if is_hero else INK
        for c, cell in zip(colx, row):
            p.append(T(x + 26 + c, yy, cell, 27, col, "600" if is_hero else "400"))
        yy += 66
    return p


def _wrap(parts) -> str:
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
                      f'width="{W}" height="{H}">', _defs(), *parts, "</svg>"])


def _note(p, text, y=930):
    if text:
        p.append(T(M, y, text, 29, DIM))


# ------------------------------------------------------------------ slides

def s01(_):
    p = _bg() + _eyebrow(M, 300, "micro1 frontier engineering challenge 2026")
    p.append(T(M, 452, "killcount", 148, INK, "700"))
    p.append(f'<rect x="{M}" y="498" width="300" height="6" rx="3" fill="url(#rule)"/>')
    p.append(T(M, 580, "Are these tests worth anything?", 44, ORANGE, "500"))
    chips = [("12", "modules"), ("666", "injected faults"), ("4", "arms compared"),
             ("99.4%", "of reachable faults")]
    cw = 340
    for i, (v, l) in enumerate(chips):
        x = M + i * (cw + 22)
        p += _panel(x, 668, cw, 128, accent=ORANGE if i == 3 else BLUE)
        p.append(T(x + 26, 742, v, 48, INK, "700"))
        p.append(T(x + 26, 776, l, 21, DIM))
    return p


def s02(_):
    p = _head("step 01", "One prompt. What everyone does today.")
    p += _panel(M, BAND_Y, COLW, BAND_H, "generated test file", BLUE)
    p += _code(M, BAND_Y + 96, COLW, [
        ('import pytest', "#b07cd6"), ('import pagination', "#b07cd6"), "",
        ('def test_first_page():', "#61afef"),
        ('    got = page_slice(1, 10, 25)', "#d8d7d2"),
        ('    assert got == (0, 10)', "#d8d7d2"), "",
        ('def test_beyond_end():', "#61afef"),
        ('    got = page_slice(9, 10, 25)', "#d8d7d2"),
        ('    assert got == (25, 25)', "#d8d7d2"), "",
        ('def test_rejects_zero():', "#61afef"),
        ('    with pytest.raises(ValueError):', "#d8d7d2"),
        ('        total_pages(10, 0)', "#d8d7d2"),
    ], size=22, lead=38)
    rx = M + COLW + GAP
    p += _panel(rx, BAND_Y, COLW, 290, "what the numbers say", GREEN)
    for i, (v, l) in enumerate((("48", "tests written"), ("60", "assertions"))):
        p.append(T(rx + 40 + i * 300, BAND_Y + 168, v, 92, INK, "700"))
        p.append(T(rx + 40 + i * 300, BAND_Y + 216, l, 24, DIM))
    p += _panel(rx, BAND_Y + 320, COLW, 300, "line coverage", GREEN)
    p.append(T(rx + 40, BAND_Y + 452, "100%", 118, GREEN, "700"))
    p.append(f'<rect x="{rx + 40}" y="{BAND_Y + 500}" width="{COLW - 80}" height="26" rx="13" fill="#211f1c"/>')
    p.append(f'<rect x="{rx + 40}" y="{BAND_Y + 500}" width="{COLW - 80}" height="26" rx="13" fill="{GREEN}"/>')
    p.append(T(rx + 40, BAND_Y + 566, "every line of the module executed", 23, DIM))
    _note(p, "By the number every team already tracks, this module is completely tested.")
    return p


def s03(_):
    p = _head("step 02", "666 faults, injected one at a time")
    steps = [("original module", "pagination.py", BLUE), ("inject 1 fault", "AST rewrite", ORANGE),
             ("run the suite", "pytest", BLUE)]
    bw, bh, y = 330, 96, BAND_Y + 4
    for i, (t, s, c) in enumerate(steps):
        x = M + i * (bw + 62)
        p += _flowbox(x, y, bw, bh, t, s, c)
        if i < 2:
            p.append(_arrow(x + bw + 12, y + bh / 2, x + bw + 50))
    x3 = M + 3 * (bw + 62)
    p += _flowbox(x3, y - 8, 300, 60, "suite fails  =  KILLED", accent=GREEN, mono=True)
    p += _flowbox(x3, y + 62, 300, 60, "suite passes = SURVIVED", accent=RED, mono=True)
    p.append(_arrow(M + 2 * (bw + 62) + bw + 12, y + bh / 2, x3 - 12))

    p += _panel(M, BAND_Y + 168, COLW, 300, "three of the 666", ORANGE)
    for i, (a, b) in enumerate((("per_page < 1", "per_page <= 1"),
                                ("start >= total_items", "start > total_items"),
                                ("return total // per + 1", "return total // per + 0"))):
        yy = BAND_Y + 244 + i * 66
        p.append(T(M + 30, yy, a, 22, "#d8d7d2", font=MONO))
        p.append(T(M + 30, yy + 28, b, 22, RED, font=MONO))
        p.append(T(M + COLW - 40, yy + 14, "becomes", 19, MUTE, anchor="end"))
    rx = M + COLW + GAP
    p += _panel(rx, BAND_Y + 168, COLW, 300, "against the one prompt suite", RED)
    for i, (v, l, c) in enumerate((("605", "detected", INK), ("61", "SURVIVED", RED))):
        p.append(T(rx + 46 + i * 340, BAND_Y + 306, v, 104, c, "700"))
        p.append(T(rx + 46 + i * 340, BAND_Y + 350, l, 24, c if c == RED else DIM))
    p.append(T(rx + 46, BAND_Y + 420, "9.2% of injected faults went unnoticed", 24, DIM))
    _note(p, "Coverage was at 100% the whole time. It had nothing to say about any of these.")
    return p


def s04(_):
    p = _head("step 03", "Give the agent the faults it missed")
    lx = M
    p += _panel(lx, BAND_Y, COLW, BAND_H, "the loop", ORANGE)
    loop = [("write a suite", "model"), ("run 666 faults", "oracle"),
            ("read survivors", "feedback"), ("target them", "model")]
    for i, (t, s) in enumerate(loop):
        yy = BAND_Y + 96 + i * 116
        p += _flowbox(lx + 40, yy, COLW - 80, 84, t, s, ORANGE if i % 2 else BLUE)
        if i < 3:
            p.append(f'<line x1="{lx + COLW / 2}" y1="{yy + 84}" x2="{lx + COLW / 2}" y2="{yy + 112}" '
                     f'stroke="{MUTE}" stroke-width="2" marker-end="url(#ar)"/>')
    p.append(T(lx + COLW / 2, BAND_Y + 590, "repeat until no survivors remain", 21, MUTE,
               anchor="middle", font=MONO))
    rx = M + COLW + GAP
    p += _panel(rx, BAND_Y, COLW, 330, None, GREEN)
    for i, dot in enumerate((RED, "#e0b341", GREEN)):
        p.append(f'<circle cx="{rx + 34 + i * 28}" cy="{BAND_Y + 42}" r="7" fill="{dot}" opacity="0.85"/>')
    p.append(T(rx + 140, BAND_Y + 50, "make demo", 20, MUTE, "700", font=MONO))
    for i, (a, b, c) in enumerate((("submission 1", "87.5%", "9 surviving"),
                                   ("submission 2", "91.7%", "6 surviving"))):
        yy = BAND_Y + 150 + i * 74
        p.append(T(rx + 34, yy, ">", 30, ORANGE, font=MONO))
        p.append(T(rx + 66, yy, a, 27, DIM, font=MONO))
        p.append(T(rx + 330, yy, b, 34, ORANGE, "700", font=MONO))
        p.append(T(rx + 500, yy, c, 25, MUTE, font=MONO))
    p.append(T(rx + 34, BAND_Y + 300, "finish  ·  remaining survivors judged unkillable", 21, MUTE, font=MONO))
    p += _panel(rx, BAND_Y + 360, COLW, 260, "submissions used, all 12 modules", BLUE)
    p += _bars(rx + 30, BAND_Y + 424, COLW - 60,
               [("1 submission", 8, False), ("2 submissions", 83, True), ("4 submissions", 8, False)],
               lw=250, bh=38, gap=20)
    _note(p, "This feedback does not exist unless you run the tool.")
    return p


def s05(_):
    p = _head("step 04", "Where the gain comes from")
    p += _panel(M, BAND_Y, COLW + 180, 330, "mean mutation score", ORANGE)
    p += _bars(M + 30, BAND_Y + 92, COLW + 120,
               [("one prompt", 91.5, False), ("6 tries, no oracle", 91.2, False),
                ("6 tries, with the oracle", 94.5, True)], lw=300, bh=48, gap=22)
    rx = M + COLW + 180 + GAP
    p += _panel(rx, BAND_Y, X1 - rx, 330, "what each arm receives", BLUE)
    p += _table(rx, BAND_Y + 86, X1 - rx, ["arm", "tries", "sees faults"],
                [["one prompt", "1", "no"], ["control", "6", "no"], ["agent", "6", "yes"]],
                hero=2, colx=[0, 300, 430])
    p += _panel(M, BAND_Y + 380, X1 - M, 240, "attribution", RED)
    for i, (v, l, c) in enumerate((("-0.3 pp", "iteration on its own", MUTE),
                                   ("+3.3 pp", "the feedback signal", ORANGE),
                                   ("0", "modules where the agent lost", INK))):
        x = M + 40 + i * 560
        p.append(T(x, BAND_Y + 496, v, 76, c, "700"))
        p.append(T(x, BAND_Y + 540, l, 24, DIM))
    _note(p, "Six retries with nothing to aim at bought nothing at all.")
    return p


def s06(_):
    p = _head("step 05", "What the score can actually reach")
    p += _panel(M, BAND_Y, COLW, 330, "a 'killable' survivor, and its witness", PURPLE)
    p += _code(M, BAND_Y + 104, COLW, [
        ("# fault:  start >= total_items  ->  start > ...", MUTE),
        ("import pagination", "#b07cd6"),
        ("print(pagination.page_slice(3, -2, -4))", "#d8d7d2"),
        ("original -> (-4, -4)", GREEN),
        ("mutant   -> (-4, -6)", GREEN),
    ], size=23, lead=40, numbers=False)
    p.append(T(M + 26, BAND_Y + 312, "a negative page size. nobody should write this test.", 21, RED))
    rx = M + COLW + GAP
    p += _panel(rx, BAND_Y, COLW, 330, "the agent's 37 remaining survivors", ORANGE)
    p += _stack(rx + 34, BAND_Y + 96, COLW - 68, 56,
                [("no witness found", 16, MUTE), ("need absurd input", 17, RED),
                 ("a person would write", 4, GREEN)])
    p.append(T(rx + 34, BAND_Y + 268, "so the honest denominator is 633, not 666", 24, DIM))
    p += _panel(M, BAND_Y + 380, X1 - M, 240, "against the 633 reachable faults", GREEN)
    p += _bars(M + 30, BAND_Y + 452, X1 - M - 60,
               [("one prompt", 95.6, False), ("mutation guided agent", 99.4, True)],
               lw=330, bh=48, gap=24)
    _note(p, "The agent closes 86% of the gap that a good test suite could actually close.")
    return p


def s07(_):
    p = _head("step 06", "The experiment I got wrong")
    p += _panel(M, BAND_Y, COLW, 300, "what the agent was told  ·  version A", BLUE)
    p += _code(M, BAND_Y + 104, COLW, [
        ("3 faults SURVIVED:", DIM),
        ("  line  28  start >= total_items", "#d8d7d2"),
        ("            ==>  start > total_items", GREEN),
        ("  line  45  if start < 1", "#d8d7d2"),
        ("            ==>  if start <= 1", GREEN),
    ], size=22, lead=38, numbers=False)
    rx = M + COLW + GAP
    p += _panel(rx, BAND_Y, COLW, 300, "version B", RED)
    p += _code(rx, BAND_Y + 104, COLW, [
        ("3 faults SURVIVED:", DIM),
        ("  line 28", "#d8d7d2"), ("  line 45", "#d8d7d2"), ("  line 47", "#d8d7d2"),
    ], size=22, lead=38, numbers=False)
    p.append(T(rx + 26, BAND_Y + 262, "same faults. location only.", 22, RED))
    p += _panel(M, BAND_Y + 350, X1 - M, 270, "measured across all 12 modules", RED)
    p += _table(M, BAND_Y + 428, X1 - M,
                ["feedback format", "score", "bugs written in", "cost"],
                [["A · survivors as diffs", "94.5%", "0 of 3 ratified", "$4.30"],
                 ["B · survivors as line numbers", "95.5%", "2 of 3 ratified", "$8.16"]],
                hero=1, colx=[0, 620, 880, 1240])
    _note(p, "I had already written the opposite into the README before measuring it.")
    return p


def s08(_):
    p = _head("the finding", "The change that improved the score made the tests wrong")
    p += _panel(M, BAND_Y, COLW + 60, 330, "what version B wrote into the suite", RED)
    p += _code(M, BAND_Y + 118, COLW + 60, [
        ("assert pagination.total_pages(10, 10) == 2", RED),
        ("assert pagination.total_pages(20, 10) == 3", RED), "",
        ("# the docstring says 20 at 10 is 2 pages", MUTE),
    ], size=26, lead=52, numbers=False)
    rx = M + COLW + 60 + GAP
    p += _panel(rx, BAND_Y, X1 - rx, 330, "why", ORANGE)
    chain = ["told: fault on line 45", "pins down all of line 45",
             "line 45 is wrong", "the bug becomes the spec"]
    for i, step in enumerate(chain):
        yy = BAND_Y + 84 + i * 62
        p += _flowbox(rx + 30, yy, X1 - rx - 60, 48, step,
                      accent=RED if i == 3 else MUTE, mono=True)
    p += _panel(M, BAND_Y + 380, X1 - M, 240, "two different questions", PURPLE)
    p.append(T(M + 44, BAND_Y + 470, "mutation score", 34, ORANGE, "700"))
    p.append(T(M + 44, BAND_Y + 512, "does the suite pin the behaviour down?", 27, DIM))
    p.append(T(M + 44, BAND_Y + 566, "answered  ·  94.5%", 24, GREEN, font=MONO))
    p.append(f'<line x1="{M + 900}" y1="{BAND_Y + 420}" x2="{M + 900}" y2="{BAND_Y + 600}" stroke="{LINE}"/>')
    p.append(T(M + 960, BAND_Y + 470, "correctness", 34, RED, "700"))
    p.append(T(M + 960, BAND_Y + 512, "is that behaviour right?", 27, DIM))
    p.append(T(M + 960, BAND_Y + 566, "not measured by the oracle at all", 24, RED, font=MONO))
    _note(p, "Take one paragraph out of the prompt and the same model writes the top block.")
    return p


def s09(_):
    p = _head("reproducibility", "Reproduces in one command")
    stages = [("targets", "12 modules"), ("mutate", "666 faults"), ("freeze", "manifest.json"),
              ("generate", "4 arms"), ("score", "killed / total"), ("verify", "15 checks")]
    bw, y = 250, BAND_Y + 20
    for i, (t, s) in enumerate(stages):
        x = M + i * (bw + 30)
        p += _flowbox(x, y, bw, 92, t, s, ORANGE if i in (2, 5) else BLUE)
        if i < 5:
            p.append(_arrow(x + bw + 4, y + 46, x + bw + 24))
    p += _panel(M, BAND_Y + 168, COLW, 300, "from a clean machine", GREEN)
    p += _code(M, BAND_Y + 240, COLW, [
        ("make setup", GREEN), ("make probe", GREEN), ("make eval", GREEN),
        ("make report", GREEN), ("make verify", GREEN),
    ], size=27, lead=46, numbers=False)
    rx = M + COLW + GAP
    p += _panel(rx, BAND_Y + 168, COLW, 300, "what is pinned", BLUE)
    for i, line in enumerate(("666 faults frozen in a committed manifest",
                              "source hashes checked before every run",
                              "every README number cross checked",
                              "65 trace files, unedited")):
        p.append(f'<circle cx="{rx + 38}" cy="{BAND_Y + 240 + i * 54}" r="6" fill="{GREEN}"/>')
        p.append(T(rx + 66, BAND_Y + 248 + i * 54, line, 24, DIM))
    _note(p, "Local scoring of all 666 faults takes 15.6 seconds and costs nothing.")
    return p


BUILDERS = {"01_problem": s01, "02_baseline": s02, "03_oracle": s03, "04_agent": s04,
            "05_attribution": s05, "06_ceiling": s06, "07_removed": s07,
            "08_hottake": s08, "09_close": s09}


def render(spec: dict) -> str:
    sid = spec["_id"]
    parts = BUILDERS[sid](spec)
    parts += _chrome(spec["_i"], spec["_n"], spec.get("kicker", ""))
    return _wrap(parts)
