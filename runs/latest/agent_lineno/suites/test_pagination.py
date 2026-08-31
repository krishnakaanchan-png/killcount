import pytest

import pagination

SPEC_VIOLATIONS = [
    "total_pages: docstring promises the number of pages needed to show "
    "total_items at per_page each, but 'total_items // per_page + 1' adds a "
    "spurious extra page whenever total_items is an exact positive multiple "
    "of per_page (e.g. total_pages(10, 5) returns 3, not 2).",
]


# ---------------------------------------------------------------- total_pages

def test_total_pages_zero_items_is_one_empty_page():
    assert pagination.total_pages(0, 5) == 1
    assert pagination.total_pages(0, 1) == 1
    assert pagination.total_pages(0, 100) == 1


def test_total_pages_partial_page_counts():
    # non-multiples: ceil(total/per_page)
    assert pagination.total_pages(1, 5) == 1
    assert pagination.total_pages(4, 5) == 1
    assert pagination.total_pages(6, 5) == 2
    assert pagination.total_pages(9, 5) == 2
    assert pagination.total_pages(11, 5) == 3
    assert pagination.total_pages(23, 10) == 3
    assert pagination.total_pages(7, 3) == 3
    assert pagination.total_pages(1, 1000) == 1


def test_total_pages_per_page_one_is_allowed():
    # per_page == 1 is the smallest legal value, it must not raise
    assert pagination.total_pages(0, 1) == 1
    assert pagination.total_pages(1, 1) == 2  # see SPEC_VIOLATIONS


def test_total_pages_rejects_per_page_below_one():
    with pytest.raises(ValueError):
        pagination.total_pages(10, 0)
    with pytest.raises(ValueError):
        pagination.total_pages(0, 0)
    with pytest.raises(ValueError):
        pagination.total_pages(10, -3)


def test_total_pages_rejects_negative_total_items():
    with pytest.raises(ValueError):
        pagination.total_pages(-1, 5)
    with pytest.raises(ValueError):
        pagination.total_pages(-100, 1)


def test_total_pages_per_page_checked_before_total_items():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-1, 0)
    assert "per_page" in str(exc.value)


def test_total_pages_error_messages():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(5, 0)
    assert "per_page" in str(exc.value)
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-5, 5)
    assert "total_items" in str(exc.value)


# ---------------------------------------------------------------- page_slice

def test_page_slice_first_page():
    assert pagination.page_slice(1, 5, 12) == (0, 5)
    assert pagination.page_slice(1, 10, 3) == (0, 3)
    assert pagination.page_slice(1, 1, 4) == (0, 1)


def test_page_slice_middle_pages():
    assert pagination.page_slice(2, 5, 12) == (5, 10)
    assert pagination.page_slice(3, 4, 20) == (8, 12)
    assert pagination.page_slice(4, 3, 100) == (9, 12)


def test_page_slice_last_partial_page_is_truncated():
    assert pagination.page_slice(3, 5, 12) == (10, 12)
    assert pagination.page_slice(2, 10, 13) == (10, 13)
    assert pagination.page_slice(3, 5, 11) == (10, 11)


def test_page_slice_exact_final_page_is_full():
    assert pagination.page_slice(2, 5, 10) == (5, 10)
    assert pagination.page_slice(4, 3, 12) == (9, 12)


def test_page_slice_beyond_end_is_empty_at_total():
    assert pagination.page_slice(3, 5, 10) == (10, 10)
    assert pagination.page_slice(50, 5, 10) == (10, 10)
    assert pagination.page_slice(2, 5, 4) == (4, 4)


def test_page_slice_empty_collection():
    assert pagination.page_slice(1, 5, 0) == (0, 0)
    assert pagination.page_slice(7, 5, 0) == (0, 0)


def test_page_slice_exhaustive_table():
    expected = {
        1: (0, 3),
        2: (3, 6),
        3: (6, 9),
        4: (9, 10),
        5: (10, 10),
        6: (10, 10),
    }
    for page, want in expected.items():
        assert pagination.page_slice(page, 3, 10) == want


def test_page_slice_per_page_one_table():
    for page in range(1, 5):
        assert pagination.page_slice(page, 1, 3) == (
            (page - 1, page) if page <= 3 else (3, 3)
        )


def test_page_slice_rejects_page_below_one():
    with pytest.raises(ValueError):
        pagination.page_slice(0, 5, 10)
    with pytest.raises(ValueError):
        pagination.page_slice(-2, 5, 10)


def test_page_slice_error_message():
    with pytest.raises(ValueError) as exc:
        pagination.page_slice(0, 5, 10)
    assert "page" in str(exc.value)


def test_page_slice_returns_tuple_and_never_exceeds_total():
    for page in range(1, 8):
        result = pagination.page_slice(page, 3, 10)
        assert isinstance(result, tuple)
        start, end = result
        assert 0 <= start <= end <= 10
        assert end - start <= 3


# ---------------------------------------------------------------- page_window

def test_page_window_empty_when_no_pages():
    assert pagination.page_window(1, 0) == []
    assert pagination.page_window(3, -5) == []
    assert pagination.page_window(1, 0, 3) == []


def test_page_window_fewer_than_one_page_is_empty_even_fractionally():
    # anything below one whole page yields no page numbers at all
    assert pagination.page_window(1, 0.5) == []


def test_page_window_single_page():
    assert pagination.page_window(1, 1) == [1]
    assert pagination.page_window(1, 1, 5) == [1]
    assert pagination.page_window(4, 1, 3) == [1]


def test_page_window_centred_when_room_on_both_sides():
    assert pagination.page_window(5, 10) == [3, 4, 5, 6, 7]
    assert pagination.page_window(6, 20, 5) == [4, 5, 6, 7, 8]
    assert pagination.page_window(4, 100, 3) == [3, 4, 5]
    assert pagination.page_window(7, 10) == [5, 6, 7, 8, 9]


def test_page_window_slides_at_left_edge():
    assert pagination.page_window(1, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(2, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(3, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(1, 10, 3) == [1, 2, 3]


def test_page_window_slides_at_right_edge():
    assert pagination.page_window(10, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(9, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(8, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(10, 10, 3) == [8, 9, 10]
    assert pagination.page_window(9, 10, 3) == [8, 9, 10]


def test_page_window_current_beyond_total_clamps_to_last_pages():
    assert pagination.page_window(99, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(99, 4) == [1, 2, 3, 4]


def test_page_window_clamped_when_width_exceeds_total():
    assert pagination.page_window(2, 3) == [1, 2, 3]
    assert pagination.page_window(1, 3, 10) == [1, 2, 3]
    assert pagination.page_window(2, 2) == [1, 2]
    assert pagination.page_window(4, 4, 7) == [1, 2, 3, 4]


def test_page_window_default_width_is_five():
    assert pagination.page_window(5, 100) == pagination.page_window(5, 100, 5)
    assert len(pagination.page_window(5, 100)) == 5


def test_page_window_width_one():
    assert pagination.page_window(1, 10, 1) == [1]
    assert pagination.page_window(7, 10, 1) == [7]
    assert pagination.page_window(10, 10, 1) == [10]


def test_page_window_even_width():
    assert pagination.page_window(5, 10, 4) == [3, 4, 5, 6]
    assert pagination.page_window(1, 10, 4) == [1, 2, 3, 4]
    assert pagination.page_window(10, 10, 4) == [7, 8, 9, 10]
    assert pagination.page_window(6, 10, 2) == [5, 6]


def test_page_window_width_two_at_edges():
    assert pagination.page_window(1, 10, 2) == [1, 2]
    assert pagination.page_window(10, 10, 2) == [9, 10]


def test_page_window_exhaustive_table_width_five():
    expected = {
        1: [1, 2, 3, 4, 5],
        2: [1, 2, 3, 4, 5],
        3: [1, 2, 3, 4, 5],
        4: [2, 3, 4, 5, 6],
        5: [3, 4, 5, 6, 7],
        6: [4, 5, 6, 7, 8],
        7: [5, 6, 7, 8, 9],
        8: [6, 7, 8, 9, 10],
        9: [7, 8, 9, 10, 11],
        10: [8, 9, 10, 11, 12],
        11: [8, 9, 10, 11, 12],
        12: [8, 9, 10, 11, 12],
    }
    for current, want in expected.items():
        assert pagination.page_window(current, 12, 5) == want


def test_page_window_exhaustive_table_width_three():
    expected = {
        1: [1, 2, 3],
        2: [1, 2, 3],
        3: [2, 3, 4],
        4: [3, 4, 5],
        5: [4, 5, 6],
        6: [5, 6, 7],
        7: [5, 6, 7],
        8: [5, 6, 7],
    }
    for current, want in expected.items():
        assert pagination.page_window(current, 7, 3) == want


def test_page_window_exhaustive_table_width_four():
    expected = {
        1: [1, 2, 3, 4],
        2: [1, 2, 3, 4],
        3: [1, 2, 3, 4],
        4: [2, 3, 4, 5],
        5: [3, 4, 5, 6],
        6: [3, 4, 5, 6],
        7: [3, 4, 5, 6],
    }
    for current, want in expected.items():
        assert pagination.page_window(current, 6, 4) == want


def test_page_window_left_clamp_only_fires_below_page_one():
    # A window that already starts exactly at page 1 is left untouched: the
    # low-edge clamp must not reassign (a float `current` producing start
    # 1.0 is passed through verbatim, so range() rejects it).
    with pytest.raises(TypeError):
        pagination.page_window(3.0, 10)


def test_page_window_interior_window_does_no_total_arithmetic():
    # Well inside the range, `total` is only compared, never used to
    # recompute `start`, so an integral float total still yields int pages.
    window = pagination.page_window(8, 10.0)
    assert window == [6, 7, 8, 9, 10]
    assert all(isinstance(page, int) for page in window)


def test_page_window_properties_across_all_pages():
    total = 12
    for current in range(1, total + 1):
        window = pagination.page_window(current, total, 5)
        assert len(window) == 5
        assert window == list(range(window[0], window[0] + 5))
        assert window[0] >= 1
        assert window[-1] <= total
        assert current in window