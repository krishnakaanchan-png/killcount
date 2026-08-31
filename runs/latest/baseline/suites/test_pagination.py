"""Tests for pagination.py"""
import math

import pytest

import pagination


SPEC_VIOLATIONS = [
    "total_pages: docstring promises the number of pages needed to show "
    "total_items at per_page each, but the implementation computes "
    "total_items // per_page + 1, which returns one extra empty page whenever "
    "total_items is an exact multiple of per_page (e.g. total_pages(10, 5) "
    "returns 3 instead of 2).",
]


# ---------------------------------------------------------------------------
# total_pages
# ---------------------------------------------------------------------------


def test_total_pages_zero_items_is_one_empty_page():
    assert pagination.total_pages(0, 10) == 1
    assert pagination.total_pages(0, 1) == 1


def test_total_pages_fewer_items_than_per_page():
    assert pagination.total_pages(1, 10) == 1
    assert pagination.total_pages(3, 10) == 1
    assert pagination.total_pages(9, 10) == 1


def test_total_pages_partial_last_page():
    assert pagination.total_pages(11, 10) == 2
    assert pagination.total_pages(19, 10) == 2
    assert pagination.total_pages(10, 3) == 4
    assert pagination.total_pages(7, 2) == 4


def test_total_pages_matches_ceiling_for_non_multiples():
    for total_items in range(1, 40):
        for per_page in range(1, 12):
            if total_items % per_page == 0:
                continue  # see SPEC_VIOLATIONS
            expected = math.ceil(total_items / per_page)
            assert pagination.total_pages(total_items, per_page) == expected


def test_total_pages_is_monotonic_in_total_items():
    prev = pagination.total_pages(0, 4)
    for total_items in range(1, 30):
        current = pagination.total_pages(total_items, 4)
        assert current >= prev
        prev = current


def test_total_pages_rejects_per_page_below_one():
    with pytest.raises(ValueError):
        pagination.total_pages(10, 0)
    with pytest.raises(ValueError):
        pagination.total_pages(10, -3)


def test_total_pages_rejects_negative_total_items():
    with pytest.raises(ValueError):
        pagination.total_pages(-1, 10)


def test_total_pages_per_page_checked_before_total_items():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-5, 0)
    assert "per_page" in str(exc.value)


def test_total_pages_error_messages():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(5, 0)
    assert "per_page" in str(exc.value)

    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-5, 5)
    assert "total_items" in str(exc.value)


# ---------------------------------------------------------------------------
# page_slice
# ---------------------------------------------------------------------------


def test_page_slice_first_page():
    assert pagination.page_slice(1, 10, 25) == (0, 10)


def test_page_slice_middle_page():
    assert pagination.page_slice(2, 10, 25) == (10, 20)


def test_page_slice_partial_last_page():
    assert pagination.page_slice(3, 10, 25) == (20, 25)


def test_page_slice_exact_last_page():
    assert pagination.page_slice(2, 10, 20) == (10, 20)


def test_page_slice_beyond_end_is_empty_at_total():
    assert pagination.page_slice(4, 10, 25) == (25, 25)
    assert pagination.page_slice(100, 10, 25) == (25, 25)


def test_page_slice_empty_collection():
    assert pagination.page_slice(1, 10, 0) == (0, 0)
    assert pagination.page_slice(5, 10, 0) == (0, 0)


def test_page_slice_rejects_page_below_one():
    with pytest.raises(ValueError):
        pagination.page_slice(0, 10, 25)
    with pytest.raises(ValueError):
        pagination.page_slice(-2, 10, 25)


def test_page_slice_error_message():
    with pytest.raises(ValueError) as exc:
        pagination.page_slice(0, 10, 25)
    assert "page" in str(exc.value)


def test_page_slice_ranges_are_valid_and_within_bounds():
    total_items = 23
    per_page = 7
    for page in range(1, 10):
        start, end = pagination.page_slice(page, per_page, total_items)
        assert 0 <= start <= end <= total_items
        assert end - start <= per_page


def test_page_slice_covers_all_items_without_overlap():
    items = list(range(23))
    per_page = 7
    collected = []
    page = 1
    while True:
        start, end = pagination.page_slice(page, per_page, len(items))
        if start == end:
            break
        collected.extend(items[start:end])
        page += 1
    assert collected == items


def test_page_slice_per_page_one():
    assert pagination.page_slice(1, 1, 3) == (0, 1)
    assert pagination.page_slice(2, 1, 3) == (1, 2)
    assert pagination.page_slice(3, 1, 3) == (2, 3)
    assert pagination.page_slice(4, 1, 3) == (3, 3)


def test_page_slice_single_page_holds_everything():
    assert pagination.page_slice(1, 100, 5) == (0, 5)


# ---------------------------------------------------------------------------
# page_window
# ---------------------------------------------------------------------------


def test_page_window_no_pages():
    assert pagination.page_window(1, 0) == []
    assert pagination.page_window(1, -3) == []


def test_page_window_centred_when_room_on_both_sides():
    assert pagination.page_window(5, 10, width=5) == [3, 4, 5, 6, 7]
    assert pagination.page_window(6, 20, width=5) == [4, 5, 6, 7, 8]


def test_page_window_slides_at_left_edge():
    assert pagination.page_window(1, 10, width=5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(2, 10, width=5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(3, 10, width=5) == [1, 2, 3, 4, 5]


def test_page_window_slides_at_right_edge():
    assert pagination.page_window(10, 10, width=5) == [6, 7, 8, 9, 10]
    assert pagination.page_window(9, 10, width=5) == [6, 7, 8, 9, 10]
    assert pagination.page_window(8, 10, width=5) == [6, 7, 8, 9, 10]


def test_page_window_clamped_when_total_smaller_than_width():
    assert pagination.page_window(1, 3, width=5) == [1, 2, 3]
    assert pagination.page_window(2, 3, width=5) == [1, 2, 3]
    assert pagination.page_window(3, 3, width=5) == [1, 2, 3]


def test_page_window_single_page():
    assert pagination.page_window(1, 1) == [1]


def test_page_window_default_width_is_five():
    assert pagination.page_window(5, 10) == pagination.page_window(5, 10, 5)
    assert len(pagination.page_window(5, 10)) == 5


def test_page_window_even_width():
    assert pagination.page_window(5, 10, width=4) == [3, 4, 5, 6]
    assert pagination.page_window(1, 10, width=4) == [1, 2, 3, 4]
    assert pagination.page_window(10, 10, width=4) == [7, 8, 9, 10]


def test_page_window_width_one():
    assert pagination.page_window(4, 10, width=1) == [4]
    assert pagination.page_window(1, 10, width=1) == [1]
    assert pagination.page_window(10, 10, width=1) == [10]


def test_page_window_width_zero_is_empty():
    assert pagination.page_window(4, 10, width=0) == []


def test_page_window_current_out_of_range_is_clamped():
    assert pagination.page_window(0, 10, width=5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(-5, 10, width=5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(50, 10, width=5) == [6, 7, 8, 9, 10]


def test_page_window_length_and_bounds_invariants():
    for total in range(1, 15):
        for width in range(1, 8):
            for current in range(1, total + 1):
                window = pagination.page_window(current, total, width=width)
                assert len(window) == min(width, total)
                assert window == list(range(window[0], window[0] + len(window)))
                assert window[0] >= 1
                assert window[-1] <= total


def test_page_window_contains_current_when_in_range():
    for total in range(1, 15):
        for width in range(1, 8):
            for current in range(1, total + 1):
                window = pagination.page_window(current, total, width=width)
                assert current in window


def test_page_window_returns_list_of_ints():
    window = pagination.page_window(3, 7)
    assert isinstance(window, list)
    assert all(isinstance(p, int) for p in window)