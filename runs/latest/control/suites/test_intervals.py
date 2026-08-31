import pytest

import intervals


def make(items=()):
    return intervals.IntervalIndex(items)


def test_empty_index_has_no_overlaps():
    idx = make()
    assert idx.overlapping(-100, 100) == []


def test_empty_index_covered_length_is_zero():
    idx = make()
    assert idx.covered_length() == 0


def test_constructor_default_is_empty():
    idx = intervals.IntervalIndex()
    assert idx.overlapping(0, 0) == []
    assert idx.covered_length() == 0


def test_constructor_accepts_iterable_of_pairs():
    idx = make([(1, 2), (5, 6)])
    assert idx.overlapping(0, 10) == [(1, 2), (5, 6)]


def test_constructor_accepts_generator():
    idx = make((lo, lo + 1) for lo in (3, 1))
    assert idx.overlapping(0, 10) == [(1, 2), (3, 4)]


def test_constructor_sorts_input():
    idx = make([(9, 10), (0, 1), (4, 5)])
    assert idx.overlapping(-1, 11) == [(0, 1), (4, 5), (9, 10)]


def test_constructor_rejects_reversed_interval():
    with pytest.raises(ValueError):
        make([(1, 2), (5, 4)])


def test_add_returns_none():
    idx = make()
    assert idx.add(1, 2) is None


def test_add_keeps_sorted_order_by_lo_then_hi():
    idx = make()
    idx.add(5, 8)
    idx.add(1, 9)
    idx.add(1, 2)
    idx.add(3, 3)
    assert idx.overlapping(-10, 10) == [(1, 2), (1, 9), (3, 3), (5, 8)]


def test_add_allows_single_point_interval():
    idx = make()
    idx.add(3, 3)
    assert idx.overlapping(3, 3) == [(3, 3)]


def test_add_allows_negative_bounds():
    idx = make()
    idx.add(-5, -1)
    assert idx.overlapping(-3, -3) == [(-5, -1)]


def test_add_rejects_hi_below_lo():
    idx = make()
    with pytest.raises(ValueError):
        idx.add(4, 3)


def test_add_rejects_hi_below_lo_leaves_index_unchanged():
    idx = make([(0, 1)])
    with pytest.raises(ValueError):
        idx.add(10, 9)
    assert idx.overlapping(-100, 100) == [(0, 1)]


def test_add_keeps_duplicates():
    idx = make()
    idx.add(2, 4)
    idx.add(2, 4)
    assert idx.overlapping(2, 4) == [(2, 4), (2, 4)]


def test_overlapping_rejects_hi_below_lo():
    idx = make([(0, 5)])
    with pytest.raises(ValueError):
        idx.overlapping(3, 2)


def test_overlapping_allows_point_query():
    idx = make([(0, 5)])
    assert idx.overlapping(2, 2) == [(0, 5)]


def test_overlapping_touching_at_query_upper_end():
    idx = make([(5, 10)])
    assert idx.overlapping(1, 5) == [(5, 10)]


def test_overlapping_touching_at_query_lower_end():
    idx = make([(1, 5)])
    assert idx.overlapping(5, 9) == [(1, 5)]


def test_overlapping_excludes_interval_entirely_above():
    idx = make([(6, 10)])
    assert idx.overlapping(1, 5) == []


def test_overlapping_excludes_interval_entirely_below():
    idx = make([(1, 4)])
    assert idx.overlapping(5, 9) == []


def test_overlapping_point_interval_touching_point_query():
    idx = make([(3, 3)])
    assert idx.overlapping(3, 3) == [(3, 3)]
    assert idx.overlapping(3, 7) == [(3, 3)]
    assert idx.overlapping(0, 3) == [(3, 3)]
    assert idx.overlapping(4, 7) == []
    assert idx.overlapping(0, 2) == []


def test_overlapping_includes_containing_and_contained():
    idx = make([(0, 100), (40, 41)])
    assert idx.overlapping(40, 60) == [(0, 100), (40, 41)]


def test_overlapping_returns_subset_in_stored_order():
    idx = make([(10, 12), (0, 1), (2, 20), (2, 3)])
    assert idx.overlapping(2, 11) == [(2, 3), (2, 20), (10, 12)]


def test_overlapping_result_is_a_new_list():
    idx = make([(0, 1)])
    got = idx.overlapping(0, 1)
    got.append((99, 99))
    assert idx.overlapping(0, 1) == [(0, 1)]


def test_overlapping_does_not_modify_index():
    idx = make([(0, 1), (2, 3)])
    idx.overlapping(0, 0)
    assert idx.overlapping(-1, 4) == [(0, 1), (2, 3)]


def test_overlapping_with_floats():
    idx = make([(0.5, 1.5)])
    assert idx.overlapping(1.5, 2.5) == [(0.5, 1.5)]
    assert idx.overlapping(1.6, 2.5) == []


def test_covered_length_single_interval():
    idx = make([(2, 7)])
    assert idx.covered_length() == 5


def test_covered_length_single_point_is_zero():
    idx = make([(3, 3)])
    assert idx.covered_length() == 0


def test_covered_length_two_points_same_place_is_zero():
    idx = make([(3, 3), (3, 3)])
    assert idx.covered_length() == 0


def test_covered_length_disjoint_intervals_sum():
    idx = make([(0, 1), (5, 7)])
    assert idx.covered_length() == 3


def test_covered_length_three_disjoint_intervals():
    idx = make([(0, 1), (5, 7), (10, 14)])
    assert idx.covered_length() == 7


def test_covered_length_counts_overlap_once():
    idx = make([(0, 5), (1, 10)])
    assert idx.covered_length() == 10


def test_covered_length_nested_interval_does_not_extend():
    idx = make([(0, 10), (2, 3)])
    assert idx.covered_length() == 10


def test_covered_length_touching_intervals_merge():
    idx = make([(0, 2), (2, 5)])
    assert idx.covered_length() == 5


def test_covered_length_unsorted_insertion_order():
    idx = make()
    for lo, hi in [(20, 25), (0, 4), (3, 5), (24, 30)]:
        idx.add(lo, hi)
    assert idx.covered_length() == 15


def test_covered_length_mixed_chain_and_gap():
    idx = make([(0, 3), (1, 4), (4, 6), (9, 10)])
    assert idx.covered_length() == 7


def test_covered_length_negative_coordinates():
    idx = make([(-10, -5), (-6, -1)])
    assert idx.covered_length() == 9


def test_covered_length_floats():
    idx = make([(0.0, 1.5), (1.0, 2.0)])
    assert idx.covered_length() == pytest.approx(2.0)


def test_covered_length_repeatable():
    idx = make([(0, 2), (5, 6)])
    assert idx.covered_length() == 3
    assert idx.covered_length() == 3


def test_covered_length_after_add_updates():
    idx = make([(0, 2)])
    assert idx.covered_length() == 2
    idx.add(10, 13)
    assert idx.covered_length() == 5


def test_indexes_are_independent():
    a = make([(0, 1)])
    b = make()
    b.add(5, 9)
    assert a.overlapping(-10, 10) == [(0, 1)]
    assert b.overlapping(-10, 10) == [(5, 9)]