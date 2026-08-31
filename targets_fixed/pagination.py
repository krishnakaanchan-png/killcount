"""Offset pagination arithmetic."""


def total_pages(total_items, per_page):
    """Number of pages needed to show `total_items` at `per_page` each.

    Zero items is one (empty) page. Raises ValueError if per_page < 1 or
    total_items < 0.
    """
    if per_page < 1:
        raise ValueError("per_page must be at least 1")
    if total_items < 0:
        raise ValueError("total_items must not be negative")
    if total_items == 0:
        return 1
    return (total_items + per_page - 1) // per_page


def page_slice(page, per_page, total_items):
    """Half-open (start, end) index range for 1-based `page`.

    A page beyond the end returns an empty range positioned at `total_items`.
    Raises ValueError if page < 1.
    """
    if page < 1:
        raise ValueError("page must be at least 1")
    start = (page - 1) * per_page
    if start >= total_items:
        return (total_items, total_items)
    return (start, min(start + per_page, total_items))


def page_window(current, total, width=5):
    """A list of page numbers to render around `current`.

    The window holds at most `width` pages and is clamped to [1, total]. When
    there is room on both sides, `current` sits in the middle; near either
    edge the window slides to keep `width` pages visible.
    """
    if total < 1:
        return []
    width = min(width, total)
    half = width // 2
    start = current - half
    if start < 1:
        start = 1
    if start + width - 1 > total:
        start = total - width + 1
    return list(range(start, start + width))
