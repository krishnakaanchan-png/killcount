import pytest

import date_ranges


def test_normalise_empty_input():
    assert date_ranges.normalise([]) == []


def test_normalise_single_span_kept():
    assert date_ranges.normalise([(2, 5)]) == [(2, 5)]


def test_normalise_drops_empty_span():
    assert date_ranges.normalise([(3, 3)]) == []


def test_normalise_drops_reversed_span():
    assert date_ranges.normalise([(7, 2)]) == []


def test_normalise_keeps_only_nonempty():
    assert date_ranges.normalise([(1, 2), (5, 5), (8, 3), (9, 11)]) == [(1, 2), (9, 11)]


def test_normalise_sorts_disjoint_spans():
    assert date_ranges.normalise([(10, 12), (1, 3), (5, 6)]) == [(1, 3), (5, 6), (10, 12)]


def test_normalise_merges_touching_spans():
    assert date_ranges.normalise([(0, 1), (1, 2)]) == [(0, 2)]


def test_normalise_merges_touching_spans_out_of_order():
    assert date_ranges.normalise([(4, 9), (1, 4)]) == [(1, 9)]


def test_normalise_does_not_merge_gap_of_one():
    assert date_ranges.normalise([(0, 1), (2, 3)]) == [(0, 1), (2, 3)]


def test_normalise_merges_overlapping_spans():
    assert date_ranges.normalise([(0, 5), (3, 8)]) == [(0, 8)]


def test_normalise_nested_span_keeps_outer_end():
    assert date_ranges.normalise([(0, 10), (2, 5)]) == [(0, 10)]


def test_normalise_nested_span_unsorted_input():
    assert date_ranges.normalise([(2, 5), (0, 10), (6, 7)]) == [(0, 10)]


def test_normalise_chain_of_merges():
    assert date_ranges.normalise([(5, 7), (1, 3), (2, 6)]) == [(1, 7)]


def test_normalise_merge_touching_at_second_position():
    assert date_ranges.normalise([(0, 1), (5, 6), (6, 8)]) == [(0, 1), (5, 8)]


def test_normalise_merge_overlap_at_second_position():
    assert date_ranges.normalise([(0, 1), (5, 7), (6, 9)]) == [(0, 1), (5, 9)]


def test_normalise_nested_span_at_second_position():
    assert date_ranges.normalise([(0, 1), (5, 20), (6, 9)]) == [(0, 1), (5, 20)]


def test_normalise_merge_only_last_group_of_three():
    assert date_ranges.normalise([(0, 1), (3, 4), (10, 12), (11, 15)]) == [
        (0, 1),
        (3, 4),
        (10, 15),
    ]


def test_normalise_two_separate_merge_groups():
    assert date_ranges.normalise([(0, 2), (1, 4), (10, 12), (12, 14)]) == [(0, 4), (10, 14)]


def test_normalise_identical_spans_collapse():
    assert date_ranges.normalise([(1, 4), (1, 4), (1, 4)]) == [(1, 4)]


def test_normalise_identical_spans_after_a_first_group():
    assert date_ranges.normalise([(0, 1), (7, 9), (7, 9)]) == [(0, 1), (7, 9)]


def test_normalise_same_start_different_ends():
    assert date_ranges.normalise([(1, 3), (1, 9)]) == [(1, 9)]


def test_normalise_does_not_modify_input():
    spans = [(5, 6), (1, 2), (2, 3)]
    original = list(spans)
    date_ranges.normalise(spans)
    assert spans == original


def test_normalise_returns_new_list():
    spans = [(1, 2)]
    out = date_ranges.normalise(spans)
    assert out is not spans
    out.append((100, 200))
    assert spans == [(1, 2)]


def test_normalise_accepts_generator():
    gen = ((s, s + 2) for s in (0, 1, 10))
    assert date_ranges.normalise(gen) == [(0, 3), (10, 12)]


def test_normalise_negative_coordinates():
    assert date_ranges.normalise([(-5, -3), (-3, 0), (2, 4)]) == [(-5, 0), (2, 4)]


def test_normalise_many_spans_mixed():
    spans = [(20, 25), (0, 3), (24, 30), (3, 4), (40, 41), (-2, -1)]
    assert date_ranges.normalise(spans) == [(-2, -1), (0, 4), (20, 30), (40, 41)]


def test_subtract_no_holes_returns_normalised_spans():
    assert date_ranges.subtract([(3, 5), (1, 3)], []) == [(1, 5)]


def test_subtract_hole_not_touching_span():
    assert date_ranges.subtract([(0, 3)], [(5, 8)]) == [(0, 3)]


def test_subtract_hole_before_span():
    assert date_ranges.subtract([(10, 20)], [(0, 5)]) == [(10, 20)]


def test_subtract_hole_adjacent_after_span():
    assert date_ranges.subtract([(0, 5)], [(5, 10)]) == [(0, 5)]


def test_subtract_hole_adjacent_before_span():
    assert date_ranges.subtract([(5, 10)], [(0, 5)]) == [(5, 10)]


def test_subtract_hole_splits_span_in_two():
    assert date_ranges.subtract([(0, 10)], [(4, 6)]) == [(0, 4), (6, 10)]


def test_subtract_hole_trims_left_edge():
    assert date_ranges.subtract([(0, 5)], [(0, 3)]) == [(3, 5)]


def test_subtract_hole_trims_left_edge_from_before():
    assert date_ranges.subtract([(0, 5)], [(-4, 3)]) == [(3, 5)]


def test_subtract_hole_trims_right_edge():
    assert date_ranges.subtract([(0, 5)], [(3, 5)]) == [(0, 3)]


def test_subtract_hole_trims_right_edge_from_beyond():
    assert date_ranges.subtract([(0, 5)], [(3, 99)]) == [(0, 3)]


def test_subtract_hole_covering_whole_span():
    assert date_ranges.subtract([(2, 8)], [(2, 8)]) == []


def test_subtract_hole_strictly_containing_span():
    assert date_ranges.subtract([(2, 8)], [(0, 100)]) == []


def test_subtract_empty_hole_is_ignored():
    assert date_ranges.subtract([(0, 10)], [(5, 5)]) == [(0, 10)]


def test_subtract_reversed_hole_is_ignored():
    assert date_ranges.subtract([(0, 10)], [(8, 2)]) == [(0, 10)]


def test_subtract_normalises_overlapping_holes():
    assert date_ranges.subtract([(0, 10)], [(2, 5), (4, 7)]) == [(0, 2), (7, 10)]


def test_subtract_multiple_holes_unsorted():
    assert date_ranges.subtract([(0, 10)], [(6, 8), (2, 3)]) == [(0, 2), (3, 6), (8, 10)]


def test_subtract_hole_across_two_spans():
    assert date_ranges.subtract([(0, 5), (10, 15)], [(3, 12)]) == [(0, 3), (12, 15)]


def test_subtract_hole_between_two_spans_changes_nothing():
    assert date_ranges.subtract([(0, 5), (10, 15)], [(6, 8)]) == [(0, 5), (10, 15)]


def test_subtract_empty_spans():
    assert date_ranges.subtract([], [(0, 5)]) == []


def test_subtract_result_is_sorted_and_disjoint():
    result = date_ranges.subtract([(0, 30)], [(5, 6), (10, 12), (20, 25)])
    assert result == [(0, 5), (6, 10), (12, 20), (25, 30)]
    assert result == date_ranges.normalise(result)


def test_subtract_does_not_modify_inputs():
    spans = [(0, 10)]
    holes = [(4, 6)]
    date_ranges.subtract(spans, holes)
    assert spans == [(0, 10)]
    assert holes == [(4, 6)]


def test_subtract_touching_spans_are_merged_first():
    assert date_ranges.subtract([(0, 5), (5, 10)], [(4, 6)]) == [(0, 4), (6, 10)]


def test_subtract_many_spans_many_holes():
    spans = [(0, 10), (20, 30), (40, 50)]
    holes = [(5, 25), (45, 46)]
    assert date_ranges.subtract(spans, holes) == [(0, 5), (25, 30), (40, 45), (46, 50)]


def test_total_length_empty():
    assert date_ranges.total_length([]) == 0


def test_total_length_single():
    assert date_ranges.total_length([(2, 7)]) == 5


def test_total_length_disjoint_sum():
    assert date_ranges.total_length([(0, 2), (10, 13)]) == 5


def test_total_length_counts_overlap_once():
    assert date_ranges.total_length([(0, 5), (3, 8)]) == 8


def test_total_length_ignores_empty_spans():
    assert date_ranges.total_length([(4, 4), (1, 2)]) == 1


def test_total_length_negative_coordinates():
    assert date_ranges.total_length([(-5, -1)]) == 4


def test_total_length_after_subtract():
    assert date_ranges.total_length(date_ranges.subtract([(0, 10)], [(3, 5)])) == 8