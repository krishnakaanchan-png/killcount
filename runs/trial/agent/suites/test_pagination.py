import pytest

import pagination


SPEC_VIOLATIONS = [
    "total_pages: docstring promises the number of pages needed to show "
    "total_items at per_page each, but the code computes "
    "total_items // per_page + 1, which yields one spurious extra page "
    "whenever total_items is an exact positive multiple of per_page "
    "(e.g. total_pages(10, 5) returns 3 instead of 2).",
]


# ---------------------------------------------------------------- total_pages

def test_total_pages_zero_items_is_one_empty_page():
    assert pagination.total_pages(0, 5) == 1


def test_total_pages_zero_items_with_per_page_one():
    # exercises the per_page == 1 boundary without touching the
    # exact-multiple spec violation
    assert pagination.total_pages(0, 1) == 1


def test_total_pages_partial_single_page():
    assert pagination.total_pages(1, 5) == 1
    assert pagination.total_pages(4, 5) == 1


def test_total_pages_partial_multiple_pages():
    assert pagination.total_pages(6, 5) == 2
    assert pagination.total_pages(11, 5) == 3
    assert pagination.total_pages(9, 4) == 3
    assert pagination.total_pages(101, 100) == 2


def test_total_pages_one_extra_item_adds_one_page_when_per_page_is_one():
    # With per_page == 1 each additional item must add exactly one page,
    # whatever the base offset happens to be.
    for items in range(1, 6):
        assert (
            pagination.total_pages(items + 1, 1)
            - pagination.total_pages(items, 1)
        ) == 1


def test_total_pages_is_monotonic_in_total_items():
    seq = [pagination.total_pages(n, 3) for n in range(0, 15)]
    assert all(b >= a for a, b in zip(seq, seq[1:]))
    assert seq[0] == 1
    assert seq[1] == 1


def test_total_pages_rejects_per_page_below_one():
    with pytest.raises(ValueError):
        pagination.total_pages(10, 0)
    with pytest.raises(ValueError):
        pagination.total_pages(10, -1)
    with pytest.raises(ValueError):
        pagination.total_pages(0, 0)


def test_total_pages_rejects_negative_total_items():
    with pytest.raises(ValueError):
        pagination.total_pages(-1, 5)
    with pytest.raises(ValueError):
        pagination.total_pages(-7, 5)


def test_total_pages_per_page_checked_before_total_items():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-1, 0)
    assert "per_page" in str(exc.value)


def test_total_pages_negative_total_items_message():
    with pytest.raises(ValueError) as exc:
        pagination.total_pages(-1, 5)
    assert "total_items" in str(exc.value)


# ---------------------------------------------------------------- page_slice

def test_page_slice_first_page():
    assert pagination.page_slice(1, 10, 100) == (0, 10)


def test_page_slice_middle_page():
    assert pagination.page_slice(2, 5, 20) == (5, 10)
    assert pagination.page_slice(4, 5, 20) == (15, 20)


def test_page_slice_last_partial_page_is_truncated():
    assert pagination.page_slice(3, 5, 12) == (10, 12)
    assert pagination.page_slice(1, 5, 3) == (0, 3)


def test_page_slice_page_beyond_end_is_empty_at_total():
    assert pagination.page_slice(3, 5, 10) == (10, 10)
    assert pagination.page_slice(9, 5, 12) == (12, 12)
    assert pagination.page_slice(2, 5, 3) == (3, 3)
    assert pagination.page_slice(4, 5, 12) == (12, 12)


def test_page_slice_no_items():
    assert pagination.page_slice(1, 10, 0) == (0, 0)


def test_page_slice_rejects_page_below_one():
    with pytest.raises(ValueError):
        pagination.page_slice(0, 10, 100)
    with pytest.raises(ValueError):
        pagination.page_slice(-3, 10, 100)


def test_page_slice_page_error_message():
    with pytest.raises(ValueError) as exc:
        pagination.page_slice(0, 10, 100)
    assert "page" in str(exc.value)


def test_page_slice_pages_tile_the_range_without_gaps():
    total, per = 13, 4
    covered = []
    for page in range(1, 5):
        start, end = pagination.page_slice(page, per, total)
        assert 0 <= start <= end <= total
        covered.extend(range(start, end))
    assert covered == list(range(total))


def test_page_slice_general_invariants():
    for total in range(0, 9):
        for per in range(1, 5):
            for page in range(1, 7):
                start, end = pagination.page_slice(page, per, total)
                assert 0 <= start <= end <= total
                assert end - start <= per
                expected_start = min((page - 1) * per, total)
                assert start == expected_start
                assert end == min(expected_start + per, total)


# ---------------------------------------------------------------- page_window

def test_page_window_empty_for_no_pages():
    assert pagination.page_window(1, 0) == []
    assert pagination.page_window(1, -4) == []


def test_page_window_single_page():
    assert pagination.page_window(1, 1) == [1]
    assert pagination.page_window(1, 1, 5) == [1]
    assert pagination.page_window(7, 1, 5) == [1]


def test_page_window_centred_when_room_on_both_sides():
    assert pagination.page_window(5, 10, 5) == [3, 4, 5, 6, 7]
    assert pagination.page_window(6, 20, 5) == [4, 5, 6, 7, 8]
    assert pagination.page_window(7, 10, 5) == [5, 6, 7, 8, 9]


def test_page_window_default_width_is_five():
    assert pagination.page_window(5, 10) == [3, 4, 5, 6, 7]
    assert len(pagination.page_window(4, 100)) == 5


def test_page_window_slides_at_left_edge():
    assert pagination.page_window(1, 10, 5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(2, 10, 5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(3, 10, 5) == [1, 2, 3, 4, 5]


def test_page_window_slides_at_right_edge():
    assert pagination.page_window(10, 10, 5) == [6, 7, 8, 9, 10]
    assert pagination.page_window(9, 10, 5) == [6, 7, 8, 9, 10]
    assert pagination.page_window(8, 10, 5) == [6, 7, 8, 9, 10]


def test_page_window_one_before_the_right_edge_does_not_slide():
    assert pagination.page_window(8, 10, 4) == [6, 7, 8, 9]
    assert pagination.page_window(6, 8, 3) == [5, 6, 7]


def test_page_window_current_out_of_range_is_clamped():
    assert pagination.page_window(0, 10, 5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(-5, 10, 5) == [1, 2, 3, 4, 5]
    assert pagination.page_window(25, 10, 5) == [6, 7, 8, 9, 10]


def test_page_window_narrower_than_width_shows_all_pages():
    assert pagination.page_window(1, 3, 5) == [1, 2, 3]
    assert pagination.page_window(3, 3, 5) == [1, 2, 3]
    assert pagination.page_window(2, 4, 5) == [1, 2, 3, 4]


def test_page_window_even_width():
    assert pagination.page_window(5, 10, 4) == [3, 4, 5, 6]
    assert pagination.page_window(1, 10, 4) == [1, 2, 3, 4]
    assert pagination.page_window(10, 10, 4) == [7, 8, 9, 10]


def test_page_window_width_one_and_two():
    assert pagination.page_window(4, 10, 1) == [4]
    assert pagination.page_window(1, 10, 1) == [1]
    assert pagination.page_window(10, 10, 1) == [10]
    assert pagination.page_window(4, 10, 2) == [3, 4]


def test_page_window_length_and_bounds_invariants():
    for total in range(1, 12):
        for current in range(-2, 15):
            for width in (1, 2, 3, 5, 7):
                win = pagination.page_window(current, total, width)
                effective = min(width, total)
                assert len(win) == effective
                assert win == list(range(win[0], win[0] + len(win)))
                assert win[0] >= 1
                assert win[-1] <= total
                # slid as little as possible away from a centred window
                expected_start = min(
                    max(current - effective // 2, 1), total - effective + 1
                )
                assert win[0] == expected_start