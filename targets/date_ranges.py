"""Merging and subtracting half-open integer intervals [start, end)."""


def normalise(spans):
    """Sort and merge overlapping or touching half-open spans.

    Input is an iterable of (start, end) pairs. Spans where start >= end are
    dropped as empty. Adjacent spans that touch exactly (a.end == b.start) are
    merged into one. Returns a new sorted list; the input is not modified.
    """
    cleaned = sorted((s, e) for s, e in spans if s < e)
    merged = []
    for start, end in cleaned:
        if merged and start <= merged[-1][1]:
            prev_start, prev_end = merged[-1]
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def subtract(spans, holes):
    """Remove every span in `holes` from `spans`.

    Both arguments are normalised first. Returns a normalised list of the
    remaining coverage. Removing a hole from the middle of a span splits it
    into two.
    """
    result = normalise(spans)
    for hole_start, hole_end in normalise(holes):
        next_result = []
        for start, end in result:
            if end <= hole_start or start >= hole_end:
                next_result.append((start, end))
                continue
            if start < hole_start:
                next_result.append((start, hole_start))
            if end > hole_end:
                next_result.append((hole_end, end))
        result = next_result
    return result


def total_length(spans):
    """Total covered length after normalisation."""
    return sum(end - start for start, end in normalise(spans))
