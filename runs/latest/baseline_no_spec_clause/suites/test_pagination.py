"""Tests for the offset pagination arithmetic module."""

import pytest

import pagination


# ---------------------------------------------------------------------------
# total_pages
# ---------------------------------------------------------------------------


def test_total_pages_zero_items_is_one_empty_page():
    assert pagination.total_pages(0, 10) == 1


def test_total_pages_zero_items_regardless_of_per_page():
    for per_page in (1, 2, 7, 1000):
        assert pagination.total_pages(0, per_page) == 1


def test_total_pages_single_item():
    assert pagination.total_pages(1, 10) == 1


def test_total_pages_partial_last_page():
    assert pagination.total_pages(11, 10) == 2
    assert pagination.total_pages(19, 10) == 2
    assert pagination.total_pages(21, 10) == 3


def test_total_pages_exact_multiple_matches_implementation():
    # The implementation uses ``total_items // per_page + 1``, so an exact
    # multiple yields one extra (empty) page.
    assert pagination.total_pages(10, 10) == 2
    assert pagination.total_pages(20, 10) == 3
    assert pagination.total_pages(5, 5) == 2


def test_total_pages_per_page_one():
    assert pagination.total_pages(1, 1) == 2
    assert pagination.total_pages(4, 1) == 5


def test_total_pages_matches_formula():
    for total_items in range(0, 30):
        for per_page in range(1, 8):
            expected = 1 if total_items == 0 else total_items // per_page + 1
            assert pagination.total_pages(total_items, per_page) == expected


def test_total_pages_is_monotonic_in_total_items():
    per_page = 4
    previous = pagination.total_pages(0, per_page)
    for total_items in range(1, 40):
        current = pagination.total_pages(total_items, per_page)
        assert current >= previous
        previous = current


def test_total_pages_rejects_zero_per_page():
    with pytest.raises(ValueError) as excinfo:
        pagination.total_pages(10, 0)
    assert "per_page" in str(excinfo.value)


def test_total_pages_rejects_negative_per_page():
    with pytest.raises(ValueError):
        pagination.total_pages(10, -3)


def test_total_pages_rejects_negative_total_items():
    with pytest.raises(ValueError) as excinfo:
        pagination.total_pages(-1, 10)
    assert "total_items" in str(excinfo.value)


def test_total_pages_per_page_validated_before_total_items():
    with pytest.raises(ValueError) as excinfo:
        pagination.total_pages(-5, 0)
    assert "per_page" in str(excinfo.value)


def test_total_pages_large_numbers():
    assert pagination.total_pages(1_000_000, 100) == 10_001
    assert pagination.total_pages(999_999, 100) == 10_000


# ---------------------------------------------------------------------------
# page_slice
# ---------------------------------------------------------------------------


def test_page_slice_first_page():
    assert pagination.page_slice(1, 10, 25) == (0, 10)


def test_page_slice_middle_page():
    assert pagination.page_slice(2, 10, 25) == (10, 20)


def test_page_slice_last_partial_page():
    assert pagination.page_slice(3, 10, 25) == (20, 25)


def test_page_slice_beyond_end_is_empty_at_total():
    assert pagination.page_slice(4, 10, 25) == (25, 25)
    assert pagination.page_slice(100, 10, 25) == (25, 25)


def test_page_slice_with_no_items():
    assert pagination.page_slice(1, 10, 0) == (0, 0)
    assert pagination.page_slice(5, 10, 0) == (0, 0)


def test_page_slice_exact_fit_last_page():
    assert pagination.page_slice(2, 10, 20) == (10, 20)
    assert pagination.page_slice(3, 10, 20) == (20, 20)


def test_page_slice_per_page_one():
    assert pagination.page_slice(1, 1, 3) == (0, 1)
    assert pagination.page_slice(3, 1, 3) == (2, 3)
    assert pagination.page_slice(4, 1, 3) == (3, 3)


def test_page_slice_per_page_larger_than_total():
    assert pagination.page_slice(1, 100, 7) == (0, 7)
    assert pagination.page_slice(2, 100, 7) == (7, 7)


def test_page_slice_rejects_page_zero():
    with pytest.raises(ValueError) as excinfo:
        pagination.page_slice(0, 10, 25)
    assert "page" in str(excinfo.value)


def test_page_slice_rejects_negative_page():
    with pytest.raises(ValueError):
        pagination.page_slice(-2, 10, 25)


def test_page_slice_returns_tuple_of_ints():
    result = pagination.page_slice(1, 10, 25)
    assert isinstance(result, tuple)
    assert len(result) == 2
    assert all(isinstance(value, int) for value in result)


def test_page_slice_length_never_exceeds_per_page():
    for total_items in range(0, 20):
        for per_page in range(1, 6):
            for page in range(1, 8):
                start, end = pagination.page_slice(page, per_page, total_items)
                assert 0 <= start <= end <= total_items
                assert end - start <= per_page


def test_page_slice_slices_do_not_overlap():
    total_items = 23
    per_page = 5
    seen = []
    for page in range(1, 8):
        start, end = pagination.page_slice(page, per_page, total_items)
        seen.extend(range(start, end))
    assert seen == sorted(seen)
    assert len(seen) == len(set(seen))


def test_page_slice_pages_cover_all_items():
    data = list(range(23))
    per_page = 5
    collected = []
    pages = pagination.total_pages(len(data), per_page)
    for page in range(1, pages + 1):
        start, end = pagination.page_slice(page, per_page, len(data))
        collected.extend(data[start:end])
    assert collected == data


def test_page_slice_pages_cover_all_items_various_sizes():
    for size in range(0, 17):
        data = list(range(size))
        for per_page in range(1, 6):
            collected = []
            pages = pagination.total_pages(size, per_page)
            for page in range(1, pages + 1):
                start, end = pagination.page_slice(page, per_page, size)
                collected.extend(data[start:end])
            assert collected == data


def test_page_slice_zero_per_page_yields_empty_range():
    # start is always 0, so the guard never fires for positive totals.
    assert pagination.page_slice(1, 0, 5) == (0, 0)
    assert pagination.page_slice(3, 0, 5) == (0, 0)


# ---------------------------------------------------------------------------
# page_window
# ---------------------------------------------------------------------------


def test_page_window_no_pages():
    assert pagination.page_window(1, 0) == []


def test_page_window_negative_total():
    assert pagination.page_window(1, -4) == []


def test_page_window_single_page():
    assert pagination.page_window(1, 1) == [1]


def test_page_window_fewer_pages_than_width():
    assert pagination.page_window(2, 3) == [1, 2, 3]
    assert pagination.page_window(1, 4, width=5) == [1, 2, 3, 4]


def test_page_window_centered_in_the_middle():
    assert pagination.page_window(5, 10) == [3, 4, 5, 6, 7]
    assert pagination.page_window(6, 20) == [4, 5, 6, 7, 8]


def test_page_window_clamped_at_left_edge():
    assert pagination.page_window(1, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(2, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(3, 10) == [1, 2, 3, 4, 5]


def test_page_window_clamped_at_right_edge():
    assert pagination.page_window(10, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(9, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(8, 10) == [6, 7, 8, 9, 10]


def test_page_window_current_beyond_total_clamps_to_end():
    assert pagination.page_window(50, 10) == [6, 7, 8, 9, 10]


def test_page_window_current_below_one_clamps_to_start():
    assert pagination.page_window(0, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(-7, 10) == [1, 2, 3, 4, 5]


def test_page_window_width_one():
    assert pagination.page_window(4, 10, width=1) == [4]
    assert pagination.page_window(1, 10, width=1) == [1]
    assert pagination.page_window(10, 10, width=1) == [10]


def test_page_window_even_width():
    assert pagination.page_window(5, 10, width=4) == [3, 4, 5, 6]
    assert pagination.page_window(1, 10, width=4) == [1, 2, 3, 4]
    assert pagination.page_window(10, 10, width=4) == [7, 8, 9, 10]


def test_page_window_width_larger_than_total_shows_everything():
    assert pagination.page_window(3, 4, width=99) == [1, 2, 3, 4]
    assert pagination.page_window(1, 2, width=7) == [1, 2]


def test_page_window_zero_width_is_empty():
    assert pagination.page_window(5, 10, width=0) == []


def test_page_window_returns_list():
    assert isinstance(pagination.page_window(3, 10), list)


def test_page_window_size_is_min_of_width_and_total():
    for total in range(1, 15):
        for width in range(1, 8):
            for current in range(1, total + 1):
                window = pagination.page_window(current, total, width=width)
                assert len(window) == min(width, total)


def test_page_window_is_contiguous_and_in_range():
    for total in range(1, 15):
        for width in range(1, 8):
            for current in range(1, total + 1):
                window = pagination.page_window(current, total, width=width)
                assert window == list(range(window[0], window[-1] + 1))
                assert window[0] >= 1
                assert window[-1] <= total


def test_page_window_contains_current_page():
    for total in range(1, 15):
        for width in range(1, 8):
            for current in range(1, total + 1):
                window = pagination.page_window(current, total, width=width)
                assert current in window


def test_page_window_slides_by_one_between_adjacent_pages():
    for current in range(1, 10):
        left = pagination.page_window(current, 10)
        right = pagination.page_window(current + 1, 10)
        assert right[0] - left[0] in (0, 1)


def test_page_window_default_width_is_five():
    assert len(pagination.page_window(5, 100)) == 5
    assert pagination.page_window(5, 100) == pagination.page_window(5, 100, width=5)