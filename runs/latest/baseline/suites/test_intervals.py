"""Tests for intervals.py"""

import pytest

import intervals


SPEC_VIOLATIONS = []


# --------------------------------------------------------------------------
# construction
# --------------------------------------------------------------------------


def test_empty_index_has_no_intervals():
    idx = intervals.IntervalIndex()
    assert idx.overlapping(-1000, 1000) == []


def test_empty_index_covered_length_is_zero():
    idx = intervals.IntervalIndex()
    assert idx.covered_length() == 0


def test_default_argument_is_not_shared_between_instances():
    a = intervals.IntervalIndex()
    b = intervals.IntervalIndex()
    a.add(0, 1)
    assert b.overlapping(-100, 100) == []


def test_init_from_tuple_of_tuples():
    idx = intervals.IntervalIndex(((1, 2), (5, 6)))
    assert idx.overlapping(0, 10) == [(1, 2), (5, 6)]


def test_init_from_list_of_lists():
    idx = intervals.IntervalIndex([[1, 2], [5, 6]])
    assert idx.overlapping(0, 10) == [(1, 2), (5, 6)]


def test_init_from_generator():
    idx = intervals.IntervalIndex((i, i + 1) for i in range(3))
    assert idx.overlapping(-10, 10) == [(0, 1), (1, 2), (2, 3)]


def test_init_sorts_intervals():
    idx = intervals.IntervalIndex([(9, 10), (0, 1), (4, 5)])
    assert idx.overlapping(-100, 100) == [(0, 1), (4, 5), (9, 10)]


def test_init_sorts_by_lo_then_hi():
    idx = intervals.IntervalIndex([(1, 9), (1, 2), (1, 5), (0, 100)])
    assert idx.overlapping(-100, 200) == [(0, 100), (1, 2), (1, 5), (1, 9)]


def test_init_rejects_inverted_interval():
    with pytest.raises(ValueError):
        intervals.IntervalIndex([(1, 2), (5, 4)])


def test_init_keeps_valid_items_added_before_failure_is_not_observable():
    # The exception must propagate; the half-built object is discarded.
    with pytest.raises(ValueError):
        intervals.IntervalIndex([(0, 1), (10, -10)])


# --------------------------------------------------------------------------
# add
# --------------------------------------------------------------------------


def test_add_single_interval():
    idx = intervals.IntervalIndex()
    idx.add(3, 7)
    assert idx.overlapping(0, 10) == [(3, 7)]


def test_add_returns_none():
    idx = intervals.IntervalIndex()
    assert idx.add(1, 2) is None


def test_add_point_interval_allowed():
    idx = intervals.IntervalIndex()
    idx.add(4, 4)
    assert idx.overlapping(4, 4) == [(4, 4)]


def test_add_rejects_hi_less_than_lo():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError):
        idx.add(5, 4)


def test_add_error_message_mentions_hi_and_lo():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError) as exc:
        idx.add(0, -1)
    assert "hi" in str(exc.value) and "lo" in str(exc.value)


def test_add_failure_does_not_store_anything():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError):
        idx.add(5, 4)
    assert idx.overlapping(-100, 100) == []
    assert idx.covered_length() == 0


def test_add_keeps_storage_sorted():
    idx = intervals.IntervalIndex()
    for lo, hi in [(5, 6), (1, 2), (3, 4), (0, 100)]:
        idx.add(lo, hi)
    assert idx.overlapping(-1, 200) == [(0, 100), (1, 2), (3, 4), (5, 6)]


def test_add_allows_duplicates():
    idx = intervals.IntervalIndex()
    idx.add(1, 2)
    idx.add(1, 2)
    assert idx.overlapping(1, 2) == [(1, 2), (1, 2)]


def test_add_negative_bounds():
    idx = intervals.IntervalIndex()
    idx.add(-10, -5)
    assert idx.overlapping(-100, 0) == [(-10, -5)]


def test_add_float_bounds():
    idx = intervals.IntervalIndex()
    idx.add(0.5, 1.5)
    assert idx.overlapping(0.0, 2.0) == [(0.5, 1.5)]


def test_add_stores_tuples():
    idx = intervals.IntervalIndex([[1, 2]])
    result = idx.overlapping(0, 5)
    assert isinstance(result[0], tuple)


# --------------------------------------------------------------------------
# overlapping
# --------------------------------------------------------------------------


def test_overlapping_rejects_inverted_query():
    idx = intervals.IntervalIndex([(1, 2)])
    with pytest.raises(ValueError):
        idx.overlapping(9, 8)


def test_overlapping_inverted_query_rejected_on_empty_index():
    idx = intervals.IntervalIndex()
    with pytest.raises(ValueError):
        idx.overlapping(1, 0)


def test_overlapping_on_empty_index_returns_empty_list():
    idx = intervals.IntervalIndex()
    assert idx.overlapping(0, 0) == []


def test_overlapping_touching_at_upper_endpoint_counts():
    idx = intervals.IntervalIndex([(1, 5)])
    assert idx.overlapping(5, 9) == [(1, 5)]


def test_overlapping_touching_at_lower_endpoint_counts():
    idx = intervals.IntervalIndex([(1, 5)])
    assert idx.overlapping(-3, 1) == [(1, 5)]


def test_overlapping_just_past_upper_endpoint_excluded():
    idx = intervals.IntervalIndex([(1, 5)])
    assert idx.overlapping(6, 9) == []


def test_overlapping_just_before_lower_endpoint_excluded():
    idx = intervals.IntervalIndex([(1, 5)])
    assert idx.overlapping(-3, 0) == []


def test_overlapping_query_contained_in_stored():
    idx = intervals.IntervalIndex([(0, 100)])
    assert idx.overlapping(40, 41) == [(0, 100)]


def test_overlapping_stored_contained_in_query():
    idx = intervals.IntervalIndex([(40, 41)])
    assert idx.overlapping(0, 100) == [(40, 41)]


def test_overlapping_identical_interval():
    idx = intervals.IntervalIndex([(2, 7)])
    assert idx.overlapping(2, 7) == [(2, 7)]


def test_overlapping_point_query_matches_point_interval():
    idx = intervals.IntervalIndex([(3, 3)])
    assert idx.overlapping(3, 3) == [(3, 3)]


def test_overlapping_point_query_misses_point_interval():
    idx = intervals.IntervalIndex([(3, 3)])
    assert idx.overlapping(4, 4) == []


def test_overlapping_point_query_inside_interval():
    idx = intervals.IntervalIndex([(0, 10)])
    assert idx.overlapping(10, 10) == [(0, 10)]


def test_overlapping_selects_only_matching_intervals():
    idx = intervals.IntervalIndex([(0, 1), (2, 3), (4, 5), (6, 7)])
    assert idx.overlapping(3, 4) == [(2, 3), (4, 5)]


def test_overlapping_results_in_sorted_stored_order():
    idx = intervals.IntervalIndex([(8, 9), (0, 3), (2, 2), (0, 1)])
    assert idx.overlapping(-100, 100) == [(0, 1), (0, 3), (2, 2), (8, 9)]


def test_overlapping_returns_new_list_each_call():
    idx = intervals.IntervalIndex([(1, 2)])
    first = idx.overlapping(0, 5)
    second = idx.overlapping(0, 5)
    assert first == second
    assert first is not second


def test_overlapping_result_mutation_does_not_affect_index():
    idx = intervals.IntervalIndex([(1, 2), (3, 4)])
    result = idx.overlapping(0, 10)
    result.append((99, 100))
    result.pop(0)
    assert idx.overlapping(0, 10) == [(1, 2), (3, 4)]


def test_overlapping_with_duplicates_returns_all_copies():
    idx = intervals.IntervalIndex([(1, 4), (1, 4), (1, 4)])
    assert idx.overlapping(2, 2) == [(1, 4), (1, 4), (1, 4)]


def test_overlapping_with_floats():
    idx = intervals.IntervalIndex([(0.0, 0.5), (0.5, 1.0), (1.25, 2.0)])
    assert idx.overlapping(0.5, 1.2) == [(0.0, 0.5), (0.5, 1.0)]


def test_overlapping_with_negative_ranges():
    idx = intervals.IntervalIndex([(-10, -5), (-4, -1), (0, 3)])
    assert idx.overlapping(-5, -4) == [(-10, -5), (-4, -1)]


def test_overlapping_reflects_later_additions():
    idx = intervals.IntervalIndex([(0, 1)])
    assert idx.overlapping(5, 6) == []
    idx.add(5, 6)
    assert idx.overlapping(5, 6) == [(5, 6)]


# --------------------------------------------------------------------------
# covered_length
# --------------------------------------------------------------------------


def test_covered_length_single_interval():
    idx = intervals.IntervalIndex([(2, 7)])
    assert idx.covered_length() == 5


def test_covered_length_single_point_is_zero():
    idx = intervals.IntervalIndex([(3, 3)])
    assert idx.covered_length() == 0


def test_covered_length_disjoint_intervals_sum():
    idx = intervals.IntervalIndex([(0, 1), (10, 13)])
    assert idx.covered_length() == 4


def test_covered_length_overlapping_counted_once():
    idx = intervals.IntervalIndex([(0, 5), (3, 8)])
    assert idx.covered_length() == 8


def test_covered_length_duplicates_counted_once():
    idx = intervals.IntervalIndex([(0, 5), (0, 5), (0, 5)])
    assert idx.covered_length() == 5


def test_covered_length_nested_interval_ignored():
    idx = intervals.IntervalIndex([(0, 10), (2, 3)])
    assert idx.covered_length() == 10


def test_covered_length_touching_intervals_merge():
    idx = intervals.IntervalIndex([(0, 1), (1, 2)])
    assert idx.covered_length() == 2


def test_covered_length_adjacent_integer_intervals_not_merged():
    # [0,1] and [2,3] share no point; union length is 1 + 1.
    idx = intervals.IntervalIndex([(0, 1), (2, 3)])
    assert idx.covered_length() == 2


def test_covered_length_unsorted_input():
    idx = intervals.IntervalIndex([(10, 12), (0, 2), (1, 3)])
    assert idx.covered_length() == 5


def test_covered_length_chain_of_overlaps():
    idx = intervals.IntervalIndex([(0, 2), (1, 4), (3, 6), (5, 10)])
    assert idx.covered_length() == 10


def test_covered_length_points_do_not_add_length():
    idx = intervals.IntervalIndex([(1, 1), (2, 2), (3, 3)])
    assert idx.covered_length() == 0


def test_covered_length_point_inside_interval():
    idx = intervals.IntervalIndex([(0, 5), (5, 5)])
    assert idx.covered_length() == 5


def test_covered_length_negative_intervals():
    idx = intervals.IntervalIndex([(-10, -8), (-5, -1)])
    assert idx.covered_length() == 6


def test_covered_length_spanning_zero():
    idx = intervals.IntervalIndex([(-3, 4)])
    assert idx.covered_length() == 7


def test_covered_length_floats():
    idx = intervals.IntervalIndex([(0.0, 1.5), (1.0, 2.5)])
    assert idx.covered_length() == pytest.approx(2.5)


def test_covered_length_updates_after_add():
    idx = intervals.IntervalIndex()
    assert idx.covered_length() == 0
    idx.add(0, 2)
    assert idx.covered_length() == 2
    idx.add(1, 5)
    assert idx.covered_length() == 5
    idx.add(10, 11)
    assert idx.covered_length() == 6


def test_covered_length_is_idempotent():
    idx = intervals.IntervalIndex([(0, 3), (2, 9)])
    first = idx.covered_length()
    second = idx.covered_length()
    assert first == second == 9


def test_covered_length_does_not_mutate_storage():
    idx = intervals.IntervalIndex([(0, 3), (2, 9), (20, 21)])
    before = idx.overlapping(-100, 100)
    idx.covered_length()
    assert idx.overlapping(-100, 100) == before


def test_covered_length_many_intervals():
    idx = intervals.IntervalIndex((i * 10, i * 10 + 4) for i in range(5))
    assert idx.covered_length() == 20


# --------------------------------------------------------------------------
# independence between instances
# --------------------------------------------------------------------------


def test_instances_are_independent():
    a = intervals.IntervalIndex([(0, 1)])
    b = intervals.IntervalIndex([(5, 6)])
    assert a.overlapping(-10, 10) == [(0, 1)]
    assert b.overlapping(-10, 10) == [(5, 6)]
    a.add(100, 200)
    assert b.overlapping(-1000, 1000) == [(5, 6)]