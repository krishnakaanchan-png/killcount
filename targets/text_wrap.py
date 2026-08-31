"""Greedy word wrapping."""


def wrap(text, width):
    """Wrap `text` into lines of at most `width` characters.

    Words are split on runs of whitespace. A word longer than `width` gets a
    line to itself and is not broken. No line has leading or trailing spaces,
    and empty input produces an empty list. Raises ValueError if width < 1.
    """
    if width < 1:
        raise ValueError("width must be at least 1")
    words = text.split()
    if not words:
        return []
    lines = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= width:
            current = current + " " + word
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def truncate(text, limit, suffix="..."):
    """Shorten `text` to at most `limit` characters, appending `suffix`.

    Text already within the limit is returned unchanged. The suffix counts
    towards the limit. When the suffix alone is as long as the limit, the
    result is the suffix truncated to `limit`. Trailing whitespace before the
    suffix is stripped.
    """
    if limit < 0:
        raise ValueError("limit must not be negative")
    if len(text) <= limit:
        return text
    if len(suffix) >= limit:
        return suffix[:limit]
    return text[: limit - len(suffix)].rstrip() + suffix
