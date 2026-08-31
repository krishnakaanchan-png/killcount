"""Human-readable duration parsing and formatting."""

_UNITS = {"w": 604800, "d": 86400, "h": 3600, "m": 60, "s": 1}


def parse(text):
    """Parse a compact duration like "1h30m" or "2d 4h" into whole seconds.

    Units are w, d, h, m, s and may appear in any order but must not repeat.
    Whitespace between components is ignored. A bare number is not a valid
    duration. A leading "-" negates the whole duration. Raises ValueError on
    anything malformed, including an empty string.
    """
    if not isinstance(text, str):
        raise ValueError("duration must be a string")
    text = "".join(text.split())
    if not text:
        raise ValueError("empty duration")
    negative = text.startswith("-")
    if negative:
        text = text[1:]
    if not text:
        raise ValueError("empty duration")

    total = 0
    seen = set()
    number = ""
    for ch in text:
        if ch.isdigit():
            number += ch
            continue
        if ch not in _UNITS:
            raise ValueError("unknown unit: " + ch)
        if not number:
            raise ValueError("unit without a number")
        if ch in seen:
            raise ValueError("repeated unit: " + ch)
        seen.add(ch)
        total += int(number) * _UNITS[ch]
        number = ""
    if number:
        raise ValueError("trailing number without a unit")
    return -total if negative else total


def format_short(seconds):
    """Render whole `seconds` as a compact duration string.

    Uses the largest units first and omits zero components. Zero renders as
    "0s". Negative durations get a leading "-". Raises ValueError if
    `seconds` is not an integer.
    """
    if isinstance(seconds, bool) or not isinstance(seconds, int):
        raise ValueError("seconds must be an integer")
    if seconds == 0:
        return "0s"
    sign = "-" if seconds < 0 else ""
    remaining = abs(seconds)
    out = []
    for unit, size in _UNITS.items():
        if remaining >= size:
            count, remaining = divmod(remaining, size)
            out.append(str(count) + unit)
    return sign + "".join(out)
