"""Tests for pagination.py"""

import pytest

import pagination

SPEC_VIOLATIONS = [
    "total_pages: docstring promises the number of pages needed to show "
    "total_items at per_page each (i.e. ceil(total_items / per_page)), but the "
    "code computes total_items // per_page + 1, which returns one page too "
    "many whenever total_items is a positive multiple of per_page "
    "(e.g. total_pages(10, 5) returns 3 instead of 2, total_pages(1, 1) "
    "returns 2 instead of 1).",
]


# --------------------------------------------------------------------------
# total_pages
# --------------------------------------------------------------------------

def test_total_pages_zero_items_is_one_empty_page():
    assert pagination.total_pages(0, 10) == 1
    assert pagination.total_pages(0, 1) == 1


def test_total_pages_single_partial_page():
    assert pagination.total_pages(1, 10) == 1
    assert pagination.total_pages(9, 10) == 1


@pytest.mark.parametrize(
    "total_items,per_page,expected",
    [
        (11, 5, 3),
        (7, 2, 4),
        (10, 3, 4),
        (99, 10, 10),
        (2, 10, 1),
        (101, 100, 2),
    ],
)
def test_total_pages_partial_last_page(total_items, per_page, expected):
    # Only cases where total_items is not an exact multiple of per_page, so
    # the documented (ceil) result and the implemented result agree.
    assert total_items % per_page != 0
    assert pagination.total_pages(total_items, per_page) == expected
    assert pagination.total_pages(total_items, per_page) == -(
        -total_items // per_page
    )


@pytest.mark.parametrize("per_page", [0, -1, -10])
def test_total_pages_rejects_bad_per_page(per_page):
    with pytest.raises(ValueError, match="per_page"):
        pagination.total_pages(10, per_page)


def test_total_pages_accepts_per_page_of_one():
    assert pagination.total_pages(0, 1) == 1  # boundary: per_page == 1 is legal


@pytest.mark.parametrize("total_items", [-1, -5])
def test_total_pages_rejects_negative_total_items(total_items):
    with pytest.raises(ValueError, match="total_items"):
        pagination.total_pages(total_items, 10)


def test_total_pages_per_page_checked_before_total_items():
    with pytest.raises(ValueError, match="per_page"):
        pagination.total_pages(-1, 0)


# --------------------------------------------------------------------------
# page_slice
# --------------------------------------------------------------------------

def test_page_slice_first_page():
    assert pagination.page_slice(1, 10, 25) == (0, 10)


def test_page_slice_middle_page():
    assert pagination.page_slice(2, 10, 25) == (10, 20)


def test_page_slice_partial_last_page():
    assert pagination.page_slice(3, 10, 25) == (20, 25)


def test_page_slice_exactly_full_last_page():
    assert pagination.page_slice(2, 10, 20) == (10, 20)


def test_page_slice_beyond_end_is_empty_at_total():
    assert pagination.page_slice(4, 10, 25) == (25, 25)
    assert pagination.page_slice(100, 10, 25) == (25, 25)


def test_page_slice_first_page_past_end_when_no_items():
    assert pagination.page_slice(1, 10, 0) == (0, 0)


def test_page_slice_page_starting_exactly_at_total_is_empty():
    assert pagination.page_slice(3, 5, 10) == (10, 10)


def test_page_slice_per_page_one():
    assert pagination.page_slice(1, 1, 3) == (0, 1)
    assert pagination.page_slice(3, 1, 3) == (2, 3)
    assert pagination.page_slice(4, 1, 3) == (3, 3)


def test_page_slice_lengths_sum_to_total():
    total = 23
    per_page = 5
    lengths = []
    for page in range(1, 6):
        start, end = pagination.page_slice(page, per_page, total)
        assert 0 <= start <= end <= total
        lengths.append(end - start)
    assert lengths == [5, 5, 5, 5, 3]
    assert sum(lengths) == total


def test_page_slice_pages_are_contiguous():
    total = 12
    per_page = 5
    prev_end = 0
    for page in range(1, 4):
        start, end = pagination.page_slice(page, per_page, total)
        assert start == prev_end
        prev_end = end
    assert prev_end == total


@pytest.mark.parametrize("page", [0, -1, -7])
def test_page_slice_rejects_bad_page(page):
    with pytest.raises(ValueError, match="page"):
        pagination.page_slice(page, 10, 100)


def test_page_slice_accepts_page_one():
    assert pagination.page_slice(1, 4, 4) == (0, 4)


def test_page_slice_returns_tuple():
    result = pagination.page_slice(1, 10, 25)
    assert isinstance(result, tuple)
    assert len(result) == 2


# --------------------------------------------------------------------------
# page_window
# --------------------------------------------------------------------------

def test_page_window_default_width_near_left_edge():
    assert pagination.page_window(1, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(2, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(3, 10) == [1, 2, 3, 4, 5]


def test_page_window_centred_when_room_on_both_sides():
    assert pagination.page_window(5, 10) == [3, 4, 5, 6, 7]
    assert pagination.page_window(6, 10) == [4, 5, 6, 7, 8]


def test_page_window_near_right_edge_slides():
    assert pagination.page_window(9, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(10, 10) == [6, 7, 8, 9, 10]


def test_page_window_width_clamped_to_total():
    assert pagination.page_window(1, 3) == [1, 2, 3]
    assert pagination.page_window(2, 3) == [1, 2, 3]
    assert pagination.page_window(3, 3) == [1, 2, 3]


def test_page_window_single_page():
    assert pagination.page_window(1, 1) == [1]


def test_page_window_explicit_width_bigger_than_total():
    assert pagination.page_window(2, 3, width=10) == [1, 2, 3]


def test_page_window_width_one():
    assert pagination.page_window(4, 10, width=1) == [4]
    assert pagination.page_window(1, 10, width=1) == [1]
    assert pagination.page_window(10, 10, width=1) == [10]


def test_page_window_odd_width_three():
    assert pagination.page_window(5, 10, width=3) == [4, 5, 6]
    assert pagination.page_window(1, 10, width=3) == [1, 2, 3]
    assert pagination.page_window(10, 10, width=3) == [8, 9, 10]


def test_page_window_even_width():
    assert pagination.page_window(5, 10, width=4) == [3, 4, 5, 6]
    assert pagination.page_window(1, 10, width=4) == [1, 2, 3, 4]
    assert pagination.page_window(10, 10, width=4) == [7, 8, 9, 10]


def test_page_window_width_seven():
    assert pagination.page_window(8, 20, width=7) == [5, 6, 7, 8, 9, 10, 11]
    assert pagination.page_window(20, 20, width=7) == [14, 15, 16, 17, 18, 19, 20]


def test_page_window_empty_when_no_pages():
    assert pagination.page_window(1, 0) == []
    assert pagination.page_window(3, -4) == []


def test_page_window_always_within_bounds_and_contains_current():
    for total in range(1, 12):
        for current in range(1, total + 1):
            for width in (1, 2, 3, 5, 8):
                window = pagination.page_window(current, total, width=width)
                assert window == list(range(window[0], window[-1] + 1))
                assert len(window) == min(width, total)
                assert window[0] >= 1
                assert window[-1] <= total
                assert current in window


def test_page_window_returns_list():
    assert isinstance(pagination.page_window(1, 10), list)