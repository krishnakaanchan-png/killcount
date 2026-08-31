import pytest

import intervals


def test_init_empty():
    ix = intervals.IntervalIndex()
    assert ix.overlapping(-100, 100) == []
    assert ix.covered_length() == 0


def test_init_from_iterable_sorts():
    ix = intervals.IntervalIndex([(5, 6), (1, 9), (1, 2)])
    assert ix.overlapping(-1000, 1000) == [(1, 2), (1, 9), (5, 6)]


def test_add_keeps_sorted_by_lo_then_hi():
    ix = intervals.IntervalIndex()
    ix.add(10, 12)
    ix.add(1, 5)
    ix.add(1, 3)
    ix.add(2, 2)
    assert ix.overlapping(0, 100) == [(1, 3), (1, 5), (2, 2), (10, 12)]


def test_add_allows_single_point():
    ix = intervals.IntervalIndex()
    ix.add(3, 3)
    assert ix.overlapping(3, 3) == [(3, 3)]


def test_add_rejects_hi_below_lo():
    ix = intervals.IntervalIndex()
    with pytest.raises(ValueError, match="hi must not be less than lo"):
        ix.add(5, 4)
    assert ix.overlapping(0, 10) == []


def test_add_error_message_nonempty():
    ix = intervals.IntervalIndex()
    with pytest.raises(ValueError) as exc:
        ix.add(0, -1)
    assert str(exc.value) == "hi must not be less than lo"


def test_init_propagates_value_error():
    with pytest.raises(ValueError, match="hi must not be less than lo"):
        intervals.IntervalIndex([(1, 2), (5, 4)])


def test_overlapping_rejects_bad_query():
    ix = intervals.IntervalIndex([(1, 2)])
    with pytest.raises(ValueError, match="hi must not be less than lo"):
        ix.overlapping(3, 2)


def test_overlapping_error_message_nonempty():
    ix = intervals.IntervalIndex()
    with pytest.raises(ValueError) as exc:
        ix.overlapping(1, -1)
    assert str(exc.value) == "hi must not be less than lo"


def test_overlapping_allows_point_query():
    ix = intervals.IntervalIndex([(1, 5)])
    assert ix.overlapping(2, 2) == [(1, 5)]


def test_overlapping_touching_left_endpoint_counts():
    ix = intervals.IntervalIndex([(5, 10)])
    assert ix.overlapping(0, 5) == [(5, 10)]
    assert ix.overlapping(0, 4) == []


def test_overlapping_touching_right_endpoint_counts():
    ix = intervals.IntervalIndex([(5, 10)])
    assert ix.overlapping(10, 20) == [(5, 10)]
    assert ix.overlapping(11, 20) == []


def test_overlapping_requires_both_conditions():
    ix = intervals.IntervalIndex([(10, 20)])
    assert ix.overlapping(0, 5) == []
    assert ix.overlapping(30, 40) == []


def test_overlapping_selects_subset_in_stored_order():
    ix = intervals.IntervalIndex([(0, 1), (2, 8), (3, 4), (9, 12), (20, 21)])
    assert ix.overlapping(4, 9) == [(2, 8), (3, 4), (9, 12)]


def test_overlapping_contained_query():
    ix = intervals.IntervalIndex([(0, 100)])
    assert ix.overlapping(40, 41) == [(0, 100)]


def test_overlapping_negative_coordinates():
    ix = intervals.IntervalIndex([(-10, -5), (-4, 0)])
    assert ix.overlapping(-5, -4) == [(-10, -5), (-4, 0)]


def test_overlapping_does_not_expose_internal_list():
    ix = intervals.IntervalIndex([(1, 2)])
    res = ix.overlapping(0, 10)
    res.append((99, 99))
    assert ix.overlapping(0, 10) == [(1, 2)]


def test_covered_length_single_interval():
    ix = intervals.IntervalIndex([(2, 7)])
    assert ix.covered_length() == 5


def test_covered_length_single_point_is_zero():
    ix = intervals.IntervalIndex([(3, 3)])
    assert ix.covered_length() == 0


def test_covered_length_disjoint():
    ix = intervals.IntervalIndex([(0, 2), (5, 9)])
    assert ix.covered_length() == 6


def test_covered_length_overlapping_counted_once():
    ix = intervals.IntervalIndex([(0, 5), (3, 8)])
    assert ix.covered_length() == 8


def test_covered_length_nested_interval_ignored():
    ix = intervals.IntervalIndex([(0, 10), (2, 3)])
    assert ix.covered_length() == 10


def test_covered_length_nested_then_extending():
    ix = intervals.IntervalIndex([(0, 10), (2, 3), (5, 20)])
    assert ix.covered_length() == 20


def test_covered_length_touching_intervals_merge():
    ix = intervals.IntervalIndex([(0, 5), (5, 11)])
    assert ix.covered_length() == 11


def test_covered_length_duplicate_intervals():
    ix = intervals.IntervalIndex([(0, 5), (0, 5), (0, 5)])
    assert ix.covered_length() == 5


def test_covered_length_mixed():
    ix = intervals.IntervalIndex([(1, 4), (2, 6), (10, 10), (12, 15), (14, 20)])
    assert ix.covered_length() == 5 + 0 + 8


def test_covered_length_insertion_order_irrelevant():
    a = intervals.IntervalIndex([(5, 20), (0, 10), (2, 3)])
    b = intervals.IntervalIndex([(0, 10), (5, 20), (2, 3)])
    assert a.covered_length() == b.covered_length() == 20


def test_covered_length_negative_span():
    ix = intervals.IntervalIndex([(-5, -1), (0, 4)])
    assert ix.covered_length() == 8


def test_covered_length_stable_across_calls():
    ix = intervals.IntervalIndex([(0, 3), (2, 9)])
    assert ix.covered_length() == 9
    assert ix.covered_length() == 9


def test_covered_length_after_add():
    ix = intervals.IntervalIndex()
    assert ix.covered_length() == 0
    ix.add(0, 4)
    assert ix.covered_length() == 4
    ix.add(4, 6)
    assert ix.covered_length() == 6
    ix.add(100, 101)
    assert ix.covered_length() == 7