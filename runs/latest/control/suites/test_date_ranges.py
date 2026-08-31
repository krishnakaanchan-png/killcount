import date_ranges


def test_normalise_empty():
    assert date_ranges.normalise([]) == []


def test_normalise_sorts_disjoint_spans():
    assert date_ranges.normalise([(5, 6), (0, 1), (2, 3)]) == [(0, 1), (2, 3), (5, 6)]


def test_normalise_drops_empty_and_inverted_spans():
    assert date_ranges.normalise([(5, 5), (7, 3)]) == []
    assert date_ranges.normalise([(0, 2), (4, 4), (9, 1)]) == [(0, 2)]


def test_normalise_merges_overlapping():
    assert date_ranges.normalise([(0, 5), (3, 8)]) == [(0, 8)]


def test_normalise_merges_touching_spans():
    assert date_ranges.normalise([(0, 1), (1, 2), (2, 3)]) == [(0, 3)]


def test_normalise_keeps_gap_of_one():
    assert date_ranges.normalise([(0, 1), (2, 3)]) == [(0, 1), (2, 3)]


def test_normalise_contained_span_does_not_shrink_result():
    assert date_ranges.normalise([(0, 10), (2, 3), (4, 5)]) == [(0, 10)]


def test_normalise_chain_merge_with_containment_then_extension():
    assert date_ranges.normalise([(0, 10), (1, 2), (9, 20), (30, 31)]) == [
        (0, 20),
        (30, 31),
    ]


def test_normalise_duplicates_collapse():
    assert date_ranges.normalise([(1, 4), (1, 4), (1, 4)]) == [(1, 4)]


def test_normalise_negative_values():
    assert date_ranges.normalise([(-5, -3), (-3, 0), (2, 4)]) == [(-5, 0), (2, 4)]


def test_normalise_returns_tuples_in_a_list():
    out = date_ranges.normalise([[0, 2], [5, 7]])
    assert isinstance(out, list)
    assert out == [(0, 2), (5, 7)]
    assert all(isinstance(item, tuple) for item in out)


def test_normalise_does_not_modify_input():
    spans = [(5, 9), (0, 1), (0, 0)]
    before = list(spans)
    result = date_ranges.normalise(spans)
    assert spans == before
    assert result is not spans


def test_normalise_accepts_generator():
    assert date_ranges.normalise((s, s + 2) for s in (4, 0)) == [(0, 2), (4, 6)]


def test_subtract_no_holes_is_normalisation():
    assert date_ranges.subtract([(3, 5), (0, 1), (1, 2)], []) == [(0, 2), (3, 5)]


def test_subtract_hole_in_middle_splits():
    assert date_ranges.subtract([(0, 10)], [(3, 5)]) == [(0, 3), (5, 10)]


def test_subtract_hole_at_left_edge():
    assert date_ranges.subtract([(0, 10)], [(0, 5)]) == [(5, 10)]


def test_subtract_hole_at_right_edge():
    assert date_ranges.subtract([(0, 10)], [(5, 10)]) == [(0, 5)]


def test_subtract_hole_covering_everything():
    assert date_ranges.subtract([(0, 10)], [(-5, 20)]) == []


def test_subtract_hole_exactly_equal_to_span():
    assert date_ranges.subtract([(2, 6)], [(2, 6)]) == []


def test_subtract_touching_holes_leave_span_intact():
    assert date_ranges.subtract([(5, 10)], [(0, 5), (10, 15)]) == [(5, 10)]


def test_subtract_disjoint_hole_leaves_span():
    assert date_ranges.subtract([(0, 5)], [(7, 9)]) == [(0, 5)]


def test_subtract_multiple_holes_from_multiple_spans():
    spans = [(0, 10), (20, 30)]
    holes = [(2, 4), (8, 22), (29, 40)]
    assert date_ranges.subtract(spans, holes) == [(0, 2), (4, 8), (22, 29)]


def test_subtract_empty_holes_are_ignored():
    assert date_ranges.subtract([(0, 4)], [(2, 2), (3, 1)]) == [(0, 4)]


def test_subtract_result_has_no_empty_spans():
    result = date_ranges.subtract([(0, 6)], [(0, 3), (3, 6)])
    assert result == []


def test_subtract_two_holes_creating_three_pieces():
    assert date_ranges.subtract([(0, 20)], [(4, 6), (10, 12)]) == [
        (0, 4),
        (6, 10),
        (12, 20),
    ]


def test_subtract_does_not_modify_inputs():
    spans = [(0, 10)]
    holes = [(2, 3)]
    date_ranges.subtract(spans, holes)
    assert spans == [(0, 10)]
    assert holes == [(2, 3)]


def test_subtract_output_is_sorted_and_disjoint():
    result = date_ranges.subtract([(0, 50)], [(40, 42), (5, 6), (20, 25)])
    assert result == sorted(result)
    for (_, end), (nxt_start, _) in zip(result, result[1:]):
        assert end < nxt_start


def test_total_length_empty():
    assert date_ranges.total_length([]) == 0


def test_total_length_simple():
    assert date_ranges.total_length([(0, 3), (10, 15)]) == 8


def test_total_length_counts_overlap_once():
    assert date_ranges.total_length([(0, 10), (5, 15)]) == 15


def test_total_length_ignores_empty_spans():
    assert date_ranges.total_length([(4, 4), (9, 2), (0, 7)]) == 7


def test_total_length_negative_span():
    assert date_ranges.total_length([(-4, -1)]) == 3


def test_total_length_matches_subtract_result():
    spans = [(0, 100)]
    holes = [(10, 20), (50, 60)]
    assert date_ranges.total_length(date_ranges.subtract(spans, holes)) == 80