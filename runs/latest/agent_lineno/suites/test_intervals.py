import random

import pytest

import intervals


def ref_covered(items):
    """Independent reference: total length of the union of closed intervals."""
    if not items:
        return 0
    segs = []
    for lo, hi in sorted(items):
        if segs and lo <= segs[-1][1]:
            if hi > segs[-1][1]:
                segs[-1][1] = hi
        else:
            segs.append([lo, hi])
    return sum(h - l for l, h in segs)


def ref_overlapping(items, lo, hi):
    return [(a, b) for a, b in sorted(items) if a <= hi and b >= lo]


def test_empty_index_has_zero_covered_length():
    idx = intervals.IntervalIndex()
    assert idx.covered_length() == 0


def test_empty_index_overlapping_returns_empty():
    idx = intervals.IntervalIndex()
    assert idx.overlapping(-100, 100) == []


def test_constructor_loads_intervals_sorted():
    idx = intervals.IntervalIndex([(5, 6), (1, 9), (1, 2), (-3, 0)])
    assert idx.overlapping(-1000, 1000) == [(-3, 0), (1, 2), (1, 9), (5, 6)]


def test_internal_storage_is_list_of_tuples():
    idx = intervals.IntervalIndex([(4, 5), (1, 2)])
    assert idx._items == [(1, 2), (4, 5)]


def test_add_keeps_sorted_order_by_lo_then_hi():
    idx = intervals.IntervalIndex()
    for lo, hi in [(10, 12), (2, 3), (2, 2), (7, 20)]:
        idx.add(lo, hi)
    assert idx.overlapping(-50, 50) == [(2, 2), (2, 3), (7, 20), (10, 12)]


def test_duplicate_intervals_are_all_kept():
    idx = intervals.IntervalIndex()
    idx.add(1, 2)
    idx.add(1, 2)
    idx.add(1, 2)
    assert idx.overlapping(0, 5) == [(1, 2), (1, 2), (1, 2)]
    assert idx.covered_length() == 1


def test_add_returns_none():
    idx = intervals.IntervalIndex()
    assert idx.add(0, 1) is None


def test_add_rejects_hi_below_lo_with_message():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError, match="hi must not be less than lo"):
        idx.add(5, 4)
    assert idx.overlapping(0, 10) == []


def test_add_error_message_exact():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError) as excinfo:
        idx.add(0, -1)
    assert str(excinfo.value) == "hi must not be less than lo"


def test_add_rejects_hi_just_below_lo_negative():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError, match="hi must not be less than lo"):
        idx.add(-3, -4)


def test_add_allows_degenerate_point_interval():
    idx = intervals.IntervalIndex()
    idx.add(3, 3)
    assert idx.overlapping(3, 3) == [(3, 3)]
    assert idx.covered_length() == 0


def test_constructor_rejects_bad_interval():
    with pytest.raises(ValueError, match="hi must not be less than lo"):
        intervals.IntervalIndex([(1, 2), (9, 8)])


def test_overlapping_rejects_hi_below_lo_with_message():
    idx = intervals.IntervalIndex([(1, 2)])
    with pytest.raises(ValueError, match="hi must not be less than lo"):
        idx.overlapping(5, 4)


def test_overlapping_error_message_exact():
    idx = intervals.IntervalIndex([(1, 2)])
    with pytest.raises(ValueError) as excinfo:
        idx.overlapping(0, -1)
    assert str(excinfo.value) == "hi must not be less than lo"


def test_overlapping_error_on_empty_index_too():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError) as excinfo:
        idx.overlapping(2, 1)
    assert str(excinfo.value) == "hi must not be less than lo"


def test_overlapping_allows_equal_bounds_query():
    idx = intervals.IntervalIndex([(1, 4)])
    assert idx.overlapping(2, 2) == [(1, 4)]


def test_overlapping_touching_on_right_endpoint_counts():
    idx = intervals.IntervalIndex([(5, 6)])
    assert idx.overlapping(3, 5) == [(5, 6)]


def test_overlapping_touching_on_left_endpoint_counts():
    idx = intervals.IntervalIndex([(1, 3)])
    assert idx.overlapping(3, 5) == [(1, 3)]


def test_overlapping_excludes_interval_just_right_of_query():
    idx = intervals.IntervalIndex([(6, 8)])
    assert idx.overlapping(3, 5) == []


def test_overlapping_excludes_interval_just_left_of_query():
    idx = intervals.IntervalIndex([(1, 2)])
    assert idx.overlapping(3, 5) == []


def test_overlapping_point_interval_touching_query_bounds():
    idx = intervals.IntervalIndex([(0, 0), (5, 5), (10, 10)])
    assert idx.overlapping(0, 5) == [(0, 0), (5, 5)]
    assert idx.overlapping(1, 4) == []


def test_overlapping_mixed_set_returns_stored_order():
    idx = intervals.IntervalIndex([(0, 1), (1, 5), (2, 3), (4, 9), (10, 11)])
    assert idx.overlapping(1, 4) == [(0, 1), (1, 5), (2, 3), (4, 9)]


def test_overlapping_contained_and_containing():
    idx = intervals.IntervalIndex([(0, 100), (40, 41)])
    assert idx.overlapping(30, 50) == [(0, 100), (40, 41)]
    assert idx.overlapping(40, 40) == [(0, 100), (40, 41)]


def test_overlapping_result_is_a_fresh_list():
    idx = intervals.IntervalIndex([(1, 2)])
    got = idx.overlapping(0, 5)
    assert isinstance(got, list)
    got.append((99, 99))
    assert idx.overlapping(0, 5) == [(1, 2)]
    assert idx._items == [(1, 2)]


def test_overlapping_elements_are_tuples():
    idx = intervals.IntervalIndex([(1, 2)])
    (item,) = idx.overlapping(0, 5)
    assert isinstance(item, tuple)
    assert item == (1, 2)


def test_overlapping_random_matches_reference():
    rng = random.Random(1234)
    for _ in range(300):
        items = []
        for _ in range(rng.randint(0, 6)):
            lo = rng.randint(0, 8)
            hi = lo + rng.randint(0, 4)
            items.append((lo, hi))
        idx = intervals.IntervalIndex(items)
        for _ in range(6):
            qlo = rng.randint(-1, 9)
            qhi = qlo + rng.randint(0, 4)
            assert idx.overlapping(qlo, qhi) == ref_overlapping(items, qlo, qhi)


def test_covered_length_single_interval():
    idx = intervals.IntervalIndex([(2, 7)])
    assert idx.covered_length() == 5


def test_covered_length_single_point_is_zero():
    idx = intervals.IntervalIndex([(3, 3)])
    assert idx.covered_length() == 0


def test_covered_length_disjoint_intervals_sum():
    idx = intervals.IntervalIndex([(0, 1), (2, 3), (4, 5)])
    assert idx.covered_length() == 3


def test_covered_length_disjoint_with_wide_gap():
    idx = intervals.IntervalIndex([(0, 2), (10, 15)])
    assert idx.covered_length() == 7


def test_covered_length_overlapping_counted_once():
    idx = intervals.IntervalIndex([(0, 5), (3, 8)])
    assert idx.covered_length() == 8


def test_covered_length_nested_interval_ignored():
    idx = intervals.IntervalIndex([(0, 10), (2, 3), (4, 4)])
    assert idx.covered_length() == 10


def test_covered_length_touching_intervals_merge():
    idx = intervals.IntervalIndex([(0, 1), (1, 2), (2, 3)])
    assert idx.covered_length() == 3


def test_covered_length_touching_point_forms_one_segment():
    # [0, 1.0] and [1.0, 3] touch, so the union is the single segment [0, 3]
    # and the answer is computed as 3 - 0, i.e. an exact int.
    idx = intervals.IntervalIndex([(0, 1.0), (1.0, 3)])
    result = idx.covered_length()
    assert result == 3
    assert isinstance(result, int)


def test_covered_length_equal_hi_keeps_current_upper_bound():
    # (1, 2.0) ends exactly where the running segment (0, 2) already ends,
    # so the running upper bound is left untouched and stays an int.
    idx = intervals.IntervalIndex([(0, 2), (1, 2.0)])
    result = idx.covered_length()
    assert result == 2
    assert isinstance(result, int)


def test_covered_length_chain_then_gap():
    idx = intervals.IntervalIndex([(0, 4), (2, 6), (6, 7), (20, 21), (20, 25)])
    assert idx.covered_length() == 12


def test_covered_length_extension_before_gap():
    idx = intervals.IntervalIndex([(0, 5), (1, 10), (20, 21)])
    assert idx.covered_length() == 11


def test_covered_length_many_alternating_segments():
    idx = intervals.IntervalIndex(
        [(0, 3), (1, 4), (10, 11), (12, 30), (13, 14), (40, 40), (41, 100)]
    )
    assert idx.covered_length() == 82


def test_covered_length_negative_coordinates():
    idx = intervals.IntervalIndex([(-10, -5), (-6, -1), (3, 4)])
    assert idx.covered_length() == 10


def test_covered_length_float_intervals():
    idx = intervals.IntervalIndex([(0.5, 1.5), (1.0, 2.0)])
    assert idx.covered_length() == pytest.approx(1.5)


def test_covered_length_unchanged_by_query():
    idx = intervals.IntervalIndex([(0, 3), (5, 6)])
    idx.overlapping(0, 10)
    assert idx.covered_length() == 4
    assert idx.covered_length() == 4


def test_covered_length_after_incremental_adds():
    idx = intervals.IntervalIndex()
    idx.add(10, 20)
    assert idx.covered_length() == 10
    idx.add(0, 1)
    assert idx.covered_length() == 11
    idx.add(15, 30)
    assert idx.covered_length() == 21
    idx.add(0, 0)
    assert idx.covered_length() == 21


def test_covered_length_first_interval_widest():
    idx = intervals.IntervalIndex([(0, 10), (1, 2)])
    assert idx.covered_length() == 10


def test_covered_length_last_interval_nested():
    idx = intervals.IntervalIndex([(0, 1), (5, 20), (6, 7)])
    assert idx.covered_length() == 16


def test_covered_length_three_gaps_uses_every_item():
    idx = intervals.IntervalIndex([(0, 1), (3, 4), (6, 7), (9, 10)])
    assert idx.covered_length() == 4


def test_covered_length_second_item_matters():
    idx = intervals.IntervalIndex([(0, 1), (2, 9), (10, 11)])
    assert idx.covered_length() == 9


def test_covered_length_random_matches_reference():
    rng = random.Random(99)
    for _ in range(500):
        items = []
        for _ in range(rng.randint(0, 7)):
            lo = rng.randint(0, 10)
            hi = lo + rng.randint(0, 5)
            items.append((lo, hi))
        idx = intervals.IntervalIndex(items)
        assert idx.covered_length() == ref_covered(items)


def test_covered_length_random_wide_values_matches_reference():
    rng = random.Random(7)
    for _ in range(300):
        items = []
        for _ in range(rng.randint(1, 5)):
            lo = rng.randint(-50, 50)
            hi = lo + rng.randint(0, 60)
            items.append((lo, hi))
        idx = intervals.IntervalIndex(items)
        assert idx.covered_length() == ref_covered(items)