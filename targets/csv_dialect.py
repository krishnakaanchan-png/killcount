"""Sniffing the delimiter and quote character of a delimited text sample."""

_CANDIDATES = (",", "\t", ";", "|")


def _split(line, delim, quote):
    """Split one line on `delim`, honouring `quote`-wrapped fields."""
    fields = []
    field = ""
    in_quotes = False
    i = 0
    while i < len(line):
        ch = line[i]
        if in_quotes:
            if ch == quote:
                if i + 1 < len(line) and line[i + 1] == quote:
                    field += quote
                    i += 2
                    continue
                in_quotes = False
            else:
                field += ch
        elif ch == quote:
            in_quotes = True
        elif ch == delim:
            fields.append(field)
            field = ""
        else:
            field += ch
        i += 1
    fields.append(field)
    return fields


def sniff(sample, quote='"'):
    """Guess the delimiter of a multi-line `sample`.

    Considers comma, tab, semicolon and pipe. The winner is the candidate that
    splits every non-empty line into the same number of fields, with that
    count being highest. Delimiters that yield only one field on every line
    are rejected. Returns None when no candidate qualifies.
    """
    lines = [ln for ln in sample.splitlines() if ln.strip()]
    if not lines:
        return None
    best = None
    best_count = 1
    for delim in _CANDIDATES:
        counts = {len(_split(ln, delim, quote)) for ln in lines}
        if len(counts) != 1:
            continue
        count = counts.pop()
        if count <= 1:
            continue
        if count > best_count:
            best_count = count
            best = delim
    return best
