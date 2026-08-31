"""Tests for pagination.py"""
import pytest

import pagination


SPEC_VIOLATIONS = [
    "total_pages: docstring promises the number of pages needed to show "
    "total_items at per_page each, but the implementation computes "
    "total_items // per_page + 1, which returns one page too many whenever "
    "total_items is an exact positive multiple of per_page "
    "(e.g. total_pages(10, 5) returns 3 instead of 2, total_pages(1, 1) "
    "returns 2 instead of 1).",
]


# ---------------------------------------------------------------------------
# total_pages
# ---------------------------------------------------------------------------

def test_total_pages_zero_items_is_one_empty_page():
    assert pagination.total_pages(0, 10) == 1


def test_total_pages_zero_items_any_per_page():
    for per_page in (1, 2, 7, 1000):
        assert pagination.total_pages(0, per_page) == 1


def test_total_pages_fewer_items_than_one_page():
    assert pagination.total_pages(1, 10) == 1
    assert pagination.total_pages(9, 10) == 1


def test_total_pages_partial_last_page():
    assert pagination.total_pages(11, 5) == 3
    assert pagination.total_pages(7, 3) == 3
    assert pagination.total_pages(6, 5) == 2


def test_total_pages_per_page_one_non_multiple_impossible_but_large_values():
    # per_page == 1 always divides evenly, so only check the documented
    # zero-items case here.
    assert pagination.total_pages(0, 1) == 1


def test_total_pages_matches_ceiling_for_non_multiples():
    for total_items in range(1, 40):
        for per_page in range(1, 8):
            if total_items % per_page == 0:
                continue  # see SPEC_VIOLATIONS
            expected = -(-total_items // per_page)
            assert pagination.total_pages(total_items, per_page) == expected


def test_total_pages_is_monotonic_in_total_items():
    per_page = 4
    previous = pagination.total_pages(0, per_page)
    for total_items in range(1, 30):
        current = pagination.total_pages(total_items, per_page)
        assert current >= previous
        previous = current


def test_total_pages_rejects_per_page_zero():
    with pytest.raises(ValueError):
        pagination.total_pages(10, 0)


def test_total_pages_rejects_negative_per_page():
    with pytest.raises(ValueError):
        pagination.total_pages(10, -3)


def test_total_pages_rejects_negative_total_items():
    with pytest.raises(ValueError):
        pagination.total_pages(-1, 10)


def test_total_pages_per_page_checked_before_total_items():
    with pytest.raises(ValueError) as excinfo:
        pagination.total_pages(-5, 0)
    assert "per_page" in str(excinfo.value)


def test_total_pages_negative_total_items_message():
    with pytest.raises(ValueError) as excinfo:
        pagination.total_pages(-5, 10)
    assert "total_items" in str(excinfo.value)


def test_total_pages_returns_int():
    assert isinstance(pagination.total_pages(11, 5), int)
    assert isinstance(pagination.total_pages(0, 5), int)


# ---------------------------------------------------------------------------
# page_slice
# ---------------------------------------------------------------------------

def test_page_slice_first_page():
    assert pagination.page_slice(1, 10, 100) == (0, 10)


def test_page_slice_middle_page():
    assert pagination.page_slice(3, 10, 100) == (20, 30)


def test_page_slice_last_full_page():
    assert pagination.page_slice(10, 10, 100) == (90, 100)


def test_page_slice_partial_last_page():
    assert pagination.page_slice(3, 5, 11) == (10, 11)


def test_page_slice_beyond_end_is_empty_at_total():
    assert pagination.page_slice(4, 5, 11) == (11, 11)
    assert pagination.page_slice(100, 5, 11) == (11, 11)


def test_page_slice_exactly_at_boundary_is_empty():
    # start == total_items -> empty range positioned at total_items
    assert pagination.page_slice(3, 5, 10) == (10, 10)


def test_page_slice_no_items():
    assert pagination.page_slice(1, 10, 0) == (0, 0)
    assert pagination.page_slice(5, 10, 0) == (0, 0)


def test_page_slice_returns_tuple_of_ints():
    start, end = pagination.page_slice(2, 7, 30)
    assert isinstance(start, int)
    assert isinstance(end, int)


def test_page_slice_rejects_page_zero():
    with pytest.raises(ValueError):
        pagination.page_slice(0, 10, 100)


def test_page_slice_rejects_negative_page():
    with pytest.raises(ValueError):
        pagination.page_slice(-2, 10, 100)


def test_page_slice_error_message_mentions_page():
    with pytest.raises(ValueError) as excinfo:
        pagination.page_slice(0, 10, 100)
    assert "page" in str(excinfo.value)


def test_page_slice_start_never_exceeds_end():
    for total_items in range(0, 15):
        for per_page in range(1, 6):
            for page in range(1, 8):
                start, end = pagination.page_slice(page, per_page, total_items)
                assert start <= end
                assert 0 <= start <= total_items
                assert 0 <= end <= total_items


def test_page_slice_pages_partition_the_items():
    total_items = 23
    per_page = 5
    covered = []
    page = 1
    while True:
        start, end = pagination.page_slice(page, per_page, total_items)
        if start == end:
            break
        covered.extend(range(start, end))
        page += 1
    assert covered == list(range(total_items))


def test_page_slice_pages_do_not_overlap():
    total_items = 17
    per_page = 4
    seen = set()
    for page in range(1, 6):
        start, end = pagination.page_slice(page, per_page, total_items)
        indices = set(range(start, end))
        assert not (indices & seen)
        seen |= indices


def test_page_slice_length_at_most_per_page():
    for page in range(1, 10):
        start, end = pagination.page_slice(page, 4, 15)
        assert end - start <= 4


def test_page_slice_consistent_with_slicing_a_list():
    data = list(range(13))
    per_page = 4
    rebuilt = []
    for page in range(1, 5):
        start, end = pagination.page_slice(page, per_page, len(data))
        rebuilt.extend(data[start:end])
    assert rebuilt == data


# ---------------------------------------------------------------------------
# page_window
# ---------------------------------------------------------------------------

def test_page_window_total_zero_is_empty():
    assert pagination.page_window(1, 0) == []


def test_page_window_negative_total_is_empty():
    assert pagination.page_window(1, -5) == []


def test_page_window_single_page():
    assert pagination.page_window(1, 1) == [1]


def test_page_window_total_smaller_than_width():
    assert pagination.page_window(2, 3) == [1, 2, 3]
    assert pagination.page_window(1, 3, width=10) == [1, 2, 3]


def test_page_window_centered_when_room_on_both_sides():
    assert pagination.page_window(5, 10) == [3, 4, 5, 6, 7]


def test_page_window_current_is_middle_element_for_odd_width():
    width = 5
    total = 20
    for current in range(3, 19):
        window = pagination.page_window(current, total, width=width)
        assert window[width // 2] == current


def test_page_window_slides_at_left_edge():
    assert pagination.page_window(1, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(2, 10) == [1, 2, 3, 4, 5]


def test_page_window_slides_at_right_edge():
    assert pagination.page_window(10, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(9, 10) == [6, 7, 8, 9, 10]


def test_page_window_clamped_to_range():
    for current in range(1, 13):
        window = pagination.page_window(current, 12)
        assert min(window) >= 1
        assert max(window) <= 12


def test_page_window_length_is_min_width_total():
    for total in range(1, 12):
        for width in range(1, 8):
            window = pagination.page_window(1, total, width=width)
            assert len(window) == min(width, total)


def test_page_window_contains_current_when_in_range():
    for total in (1, 2, 5, 9, 20):
        for current in range(1, total + 1):
            for width in (1, 2, 3, 5, 7):
                window = pagination.page_window(current, total, width=width)
                assert current in window


def test_page_window_is_contiguous_and_sorted():
    window = pagination.page_window(7, 20, width=6)
    assert window == list(range(window[0], window[0] + len(window)))


def test_page_window_width_one():
    assert pagination.page_window(4, 10, width=1) == [4]
    assert pagination.page_window(1, 10, width=1) == [1]
    assert pagination.page_window(10, 10, width=1) == [10]


def test_page_window_even_width():
    assert pagination.page_window(5, 10, width=4) == [3, 4, 5, 6]
    assert pagination.page_window(1, 10, width=4) == [1, 2, 3, 4]
    assert pagination.page_window(10, 10, width=4) == [7, 8, 9, 10]


def test_page_window_current_below_range_clamps_to_start():
    assert pagination.page_window(0, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(-4, 10) == [1, 2, 3, 4, 5]


def test_page_window_current_above_range_clamps_to_end():
    assert pagination.page_window(50, 10) == [6, 7, 8, 9, 10]


def test_page_window_returns_list_of_ints():
    window = pagination.page_window(3, 9)
    assert isinstance(window, list)
    assert all(isinstance(p, int) for p in window)


def test_page_window_default_width_is_five():
    assert pagination.page_window(5, 20) == pagination.page_window(5, 20, width=5)
    assert len(pagination.page_window(5, 20)) == 5