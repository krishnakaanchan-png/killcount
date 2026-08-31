import date_ranges

SPEC_VIOLATIONS = []


def test_normalise_empty_input():
    assert date_ranges.normalise([]) == []


def test_normalise_drops_empty_spans():
    assert date_ranges.normalise([(5, 5)]) == []
    assert date_ranges.normalise([(5, 3)]) == []
    assert date_ranges.normalise([(5, 5), (1, 4), (7, 7)]) == [(1, 4)]


def test_normalise_keeps_single_nonempty_span():
    assert date_ranges.normalise([(1, 2)]) == [(1, 2)]


def test_normalise_sorts_unsorted_input():
    assert date_ranges.normalise([(5, 6), (1, 2), (3, 4)]) == [(1, 2), (3, 4), (5, 6)]


def test_normalise_merges_touching_spans():
    assert date_ranges.normalise([(1, 2), (2, 3)]) == [(1, 3)]
    assert date_ranges.normalise([(2, 3), (1, 2)]) == [(1, 3)]


def test_normalise_does_not_merge_gap_of_one():
    assert date_ranges.normalise([(1, 2), (3, 4)]) == [(1, 2), (3, 4)]


def test_normalise_merges_overlapping_spans():
    assert date_ranges.normalise([(1, 5), (2, 7)]) == [(1, 7)]


def test_normalise_merges_nested_span_keeps_outer_end():
    assert date_ranges.normalise([(1, 10), (2, 3)]) == [(1, 10)]
    assert date_ranges.normalise([(2, 3), (1, 10)]) == [(1, 10)]


def test_normalise_merges_chain_of_three():
    assert date_ranges.normalise([(1, 3), (2, 5), (5, 9)]) == [(1, 9)]


def test_normalise_merge_only_affects_last_kept_span():
    # A merge must combine with the most recent span, not the first one.
    assert date_ranges.normalise([(0, 1), (5, 10), (6, 7)]) == [(0, 1), (5, 10)]
    assert date_ranges.normalise([(0, 1), (5, 10), (9, 14)]) == [(0, 1), (5, 14)]
    assert date_ranges.normalise([(0, 1), (3, 4), (6, 8), (7, 12)]) == [
        (0, 1),
        (3, 4),
        (6, 12),
    ]


def test_normalise_identical_duplicates():
    assert date_ranges.normalise([(4, 8), (4, 8)]) == [(4, 8)]


def test_normalise_same_start_different_end():
    assert date_ranges.normalise([(0, 2), (0, 9)]) == [(0, 9)]
    assert date_ranges.normalise([(0, 9), (0, 2)]) == [(0, 9)]


def test_normalise_negative_coordinates():
    assert date_ranges.normalise([(-5, -1), (-1, 0), (2, 3)]) == [(-5, 0), (2, 3)]


def test_normalise_does_not_modify_input():
    spans = [(5, 6), (1, 2), (2, 2)]
    copy = list(spans)
    out = date_ranges.normalise(spans)
    assert spans == copy
    assert out is not spans
    assert out == [(1, 2), (5, 6)]


def test_normalise_accepts_generator_and_lists():
    assert date_ranges.normalise(iter([(3, 4), (1, 2)])) == [(1, 2), (3, 4)]
    assert date_ranges.normalise([[1, 3], [2, 4]]) == [(1, 4)]


def test_normalise_returns_list_of_tuples():
    out = date_ranges.normalise([[1, 3]])
    assert isinstance(out, list)
    assert out == [(1, 3)]
    assert isinstance(out[0], tuple)


def test_subtract_no_holes_normalises_spans():
    assert date_ranges.subtract([(1, 3), (2, 5)], []) == [(1, 5)]
    assert date_ranges.subtract([(3, 4), (1, 2)], []) == [(1, 2), (3, 4)]


def test_subtract_empty_hole_spans_are_ignored():
    assert date_ranges.subtract([(0, 10)], [(5, 5)]) == [(0, 10)]
    assert date_ranges.subtract([(0, 10)], [(7, 2)]) == [(0, 10)]


def test_subtract_hole_in_middle_splits():
    assert date_ranges.subtract([(0, 10)], [(3, 5)]) == [(0, 3), (5, 10)]


def test_subtract_hole_at_left_edge():
    assert date_ranges.subtract([(5, 10)], [(5, 7)]) == [(7, 10)]
    assert date_ranges.subtract([(5, 10)], [(0, 7)]) == [(7, 10)]


def test_subtract_hole_at_right_edge():
    assert date_ranges.subtract([(0, 5)], [(3, 5)]) == [(0, 3)]
    assert date_ranges.subtract([(0, 5)], [(3, 99)]) == [(0, 3)]


def test_subtract_hole_covering_whole_span():
    assert date_ranges.subtract([(2, 4)], [(2, 4)]) == []
    assert date_ranges.subtract([(2, 4)], [(0, 100)]) == []


def test_subtract_hole_touching_but_disjoint():
    assert date_ranges.subtract([(0, 5)], [(5, 9)]) == [(0, 5)]
    assert date_ranges.subtract([(5, 9)], [(0, 5)]) == [(5, 9)]


def test_subtract_hole_touching_several_spans():
    assert date_ranges.subtract([(0, 5), (9, 12)], [(5, 9)]) == [(0, 5), (9, 12)]


def test_subtract_hole_entirely_outside():
    assert date_ranges.subtract([(0, 5)], [(20, 30)]) == [(0, 5)]
    assert date_ranges.subtract([(20, 30)], [(0, 5)]) == [(20, 30)]


def test_subtract_hole_spanning_several_spans():
    spans = [(0, 2), (4, 6), (8, 10)]
    assert date_ranges.subtract(spans, [(1, 9)]) == [(0, 1), (9, 10)]


def test_subtract_multiple_holes():
    assert date_ranges.subtract([(0, 20)], [(2, 4), (10, 12)]) == [
        (0, 2),
        (4, 10),
        (12, 20),
    ]


def test_subtract_normalises_holes_before_use():
    assert date_ranges.subtract([(0, 10)], [(3, 5), (4, 6)]) == [(0, 3), (6, 10)]
    assert date_ranges.subtract([(0, 10)], [(6, 8), (2, 3)]) == [
        (0, 2),
        (3, 6),
        (8, 10),
    ]


def test_subtract_result_has_no_empty_spans():
    out = date_ranges.subtract([(0, 5), (5, 10)], [(5, 6)])
    assert out == [(0, 5), (6, 10)]
    assert all(s < e for s, e in out)


def test_subtract_does_not_modify_inputs():
    spans = [(0, 10)]
    holes = [(3, 5)]
    date_ranges.subtract(spans, holes)
    assert spans == [(0, 10)]
    assert holes == [(3, 5)]


def test_subtract_empty_spans():
    assert date_ranges.subtract([], [(1, 2)]) == []
    assert date_ranges.subtract([], []) == []


def test_total_length_basic():
    assert date_ranges.total_length([(0, 5)]) == 5
    assert date_ranges.total_length([]) == 0


def test_total_length_ignores_overlap():
    assert date_ranges.total_length([(0, 5), (1, 3)]) == 5
    assert date_ranges.total_length([(0, 5), (3, 8)]) == 8


def test_total_length_merges_touching():
    assert date_ranges.total_length([(1, 2), (2, 3)]) == 2


def test_total_length_sums_disjoint():
    assert date_ranges.total_length([(0, 2), (5, 9)]) == 6


def test_total_length_drops_empty_spans():
    assert date_ranges.total_length([(4, 4), (7, 1), (0, 3)]) == 3


def test_total_length_negative_coordinates():
    assert date_ranges.total_length([(-4, -1)]) == 3