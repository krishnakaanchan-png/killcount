import pytest

import pagination

SPEC_VIOLATIONS = [
    "total_pages: docstring promises the number of pages needed to show "
    "total_items at per_page each, but the code returns total_items // per_page + 1, "
    "which yields one spurious extra page whenever total_items is an exact "
    "multiple of per_page (e.g. total_pages(10, 5) returns 3, not 2).",
]


# --- total_pages -----------------------------------------------------------

def test_total_pages_zero_items_is_one_empty_page():
    assert pagination.total_pages(0, 10) == 1
    assert pagination.total_pages(0, 1) == 1
    assert pagination.total_pages(0, 7) == 1


def test_total_pages_fewer_items_than_page_size():
    assert pagination.total_pages(1, 10) == 1
    assert pagination.total_pages(9, 10) == 1
    assert pagination.total_pages(2, 3) == 1


def test_total_pages_partial_last_page():
    assert pagination.total_pages(7, 5) == 2
    assert pagination.total_pages(11, 5) == 3
    assert pagination.total_pages(101, 10) == 11


def test_total_pages_adding_one_item_adds_at_most_one_page():
    # Docstring-level invariant: one extra item can never need two extra pages.
    for per_page in (1, 2, 3, 5):
        for total_items in range(0, 8):
            fewer = pagination.total_pages(total_items, per_page)
            more = pagination.total_pages(total_items + 1, per_page)
            assert 0 <= more - fewer <= 1


def test_total_pages_per_page_one_is_accepted():
    # per_page == 1 is the boundary of the validation, not an error.
    value = pagination.total_pages(3, 1)
    assert isinstance(value, int)
    assert value >= 3


def test_total_pages_rejects_per_page_below_one():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(10, 0)
    assert "per_page" in str(exc.value)
    with pytest.raises(ValueError):
        pagination.total_pages(10, -1)


def test_total_pages_rejects_negative_total_items():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-1, 10)
    assert "total_items" in str(exc.value)
    with pytest.raises(ValueError):
        pagination.total_pages(-100, 10)


def test_total_pages_per_page_checked_before_total_items():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-5, 0)
    assert "per_page" in str(exc.value)


# --- page_slice ------------------------------------------------------------

def test_page_slice_first_page():
    assert pagination.page_slice(1, 10, 25) == (0, 10)


def test_page_slice_middle_page():
    assert pagination.page_slice(2, 10, 25) == (10, 20)


def test_page_slice_last_partial_page():
    assert pagination.page_slice(3, 10, 25) == (20, 25)


def test_page_slice_exact_last_full_page():
    assert pagination.page_slice(2, 10, 20) == (10, 20)


def test_page_slice_beyond_end_is_empty_at_total():
    assert pagination.page_slice(4, 10, 25) == (25, 25)
    assert pagination.page_slice(3, 10, 20) == (20, 20)
    assert pagination.page_slice(99, 10, 25) == (25, 25)


def test_page_slice_no_items():
    assert pagination.page_slice(1, 10, 0) == (0, 0)
    assert pagination.page_slice(5, 10, 0) == (0, 0)


def test_page_slice_per_page_one():
    assert pagination.page_slice(1, 1, 3) == (0, 1)
    assert pagination.page_slice(2, 1, 3) == (1, 2)
    assert pagination.page_slice(3, 1, 3) == (2, 3)
    assert pagination.page_slice(4, 1, 3) == (3, 3)


def test_page_slice_length_matches_per_page_when_full():
    start, end = pagination.page_slice(2, 7, 100)
    assert (start, end) == (7, 14)
    assert end - start == 7


def test_page_slice_slices_cover_items_exactly_once():
    items = list(range(23))
    seen = []
    for page in range(1, 5):
        start, end = pagination.page_slice(page, 6, len(items))
        seen.extend(items[start:end])
    assert seen == items


def test_page_slice_rejects_page_below_one():
    with pytest.raises(ValueError) as exc:
        pagination.page_slice(0, 10, 25)
    assert "page" in str(exc.value)
    with pytest.raises(ValueError):
        pagination.page_slice(-3, 10, 25)


# --- page_window -----------------------------------------------------------

def test_page_window_centered():
    assert pagination.page_window(5, 10) == [3, 4, 5, 6, 7]
    assert pagination.page_window(6, 10) == [4, 5, 6, 7, 8]
    assert pagination.page_window(7, 10) == [5, 6, 7, 8, 9]


def test_page_window_clamped_left():
    assert pagination.page_window(1, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(2, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(3, 10) == [1, 2, 3, 4, 5]


def test_page_window_clamped_right():
    assert pagination.page_window(10, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(9, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(8, 10) == [6, 7, 8, 9, 10]


def test_page_window_all_currents_of_total_ten():
    expected = {
        1: [1, 2, 3, 4, 5],
        2: [1, 2, 3, 4, 5],
        3: [1, 2, 3, 4, 5],
        4: [2, 3, 4, 5, 6],
        5: [3, 4, 5, 6, 7],
        6: [4, 5, 6, 7, 8],
        7: [5, 6, 7, 8, 9],
        8: [6, 7, 8, 9, 10],
        9: [6, 7, 8, 9, 10],
        10: [6, 7, 8, 9, 10],
    }
    for current, window in expected.items():
        assert pagination.page_window(current, 10) == window


def test_page_window_total_smaller_than_width():
    assert pagination.page_window(2, 3) == [1, 2, 3]
    assert pagination.page_window(1, 3) == [1, 2, 3]
    assert pagination.page_window(3, 3) == [1, 2, 3]
    assert pagination.page_window(1, 1) == [1]
    assert pagination.page_window(4, 4) == [1, 2, 3, 4]


def test_page_window_empty_when_no_pages():
    assert pagination.page_window(1, 0) == []
    assert pagination.page_window(3, 0) == []
    assert pagination.page_window(1, -2) == []


def test_page_window_even_width():
    assert pagination.page_window(5, 10, width=4) == [3, 4, 5, 6]
    assert pagination.page_window(6, 10, width=4) == [4, 5, 6, 7]
    assert pagination.page_window(1, 10, width=4) == [1, 2, 3, 4]
    assert pagination.page_window(10, 10, width=4) == [7, 8, 9, 10]


def test_page_window_width_one():
    assert pagination.page_window(4, 10, width=1) == [4]
    assert pagination.page_window(1, 10, width=1) == [1]
    assert pagination.page_window(10, 10, width=1) == [10]


def test_page_window_width_two():
    assert pagination.page_window(5, 10, width=2) == [4, 5]
    assert pagination.page_window(1, 10, width=2) == [1, 2]
    assert pagination.page_window(10, 10, width=2) == [9, 10]


def test_page_window_width_three():
    assert pagination.page_window(5, 10, width=3) == [4, 5, 6]
    assert pagination.page_window(1, 10, width=3) == [1, 2, 3]
    assert pagination.page_window(10, 10, width=3) == [8, 9, 10]


def test_page_window_size_and_bounds():
    for current in range(1, 12):
        win = pagination.page_window(current, 11)
        assert len(win) == 5
        assert win == list(range(win[0], win[0] + 5))
        assert win[0] >= 1
        assert win[-1] <= 11
        assert current in win