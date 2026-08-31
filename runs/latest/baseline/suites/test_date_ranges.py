"""Tests for the date_ranges module."""

import random

import pytest

import date_ranges


SPEC_VIOLATIONS = []


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def to_ints(spans):
    """Model a collection of half-open integer spans as a set of integers."""
    out = set()
    for start, end in spans:
        out.update(range(start, end))
    return out


def assert_normalised(spans):
    """A normalised list is sorted, non-empty-span, disjoint and non-touching."""
    assert isinstance(spans, list)
    for item in spans:
        assert isinstance(item, tuple)
        assert len(item) == 2
    for start, end in spans:
        assert start < end
    for (a_start, a_end), (b_start, b_end) in zip(spans, spans[1:]):
        assert a_end < b_start, "spans must be sorted, disjoint and not touching"


# --------------------------------------------------------------------------
# normalise
# --------------------------------------------------------------------------

def test_normalise_empty_input():
    assert date_ranges.normalise([]) == []


def test_normalise_single_span_passes_through():
    assert date_ranges.normalise([(1, 5)]) == [(1, 5)]


def test_normalise_drops_zero_length_span():
    assert date_ranges.normalise([(3, 3)]) == []


def test_normalise_drops_reversed_span():
    assert date_ranges.normalise([(7, 2)]) == []


def test_normalise_keeps_only_valid_spans():
    assert date_ranges.normalise([(0, 0), (1, 2), (5, 4)]) == [(1, 2)]


def test_normalise_sorts_unsorted_input():
    assert date_ranges.normalise([(10, 12), (1, 2), (5, 6)]) == [
        (1, 2),
        (5, 6),
        (10, 12),
    ]


def test_normalise_merges_overlapping_spans():
    assert date_ranges.normalise([(1, 5), (3, 8)]) == [(1, 8)]


def test_normalise_merges_touching_spans():
    assert date_ranges.normalise([(1, 3), (3, 6)]) == [(1, 6)]


def test_normalise_does_not_merge_spans_with_a_gap():
    assert date_ranges.normalise([(1, 3), (4, 6)]) == [(1, 3), (4, 6)]


def test_normalise_merges_nested_span_into_container():
    assert date_ranges.normalise([(0, 100), (10, 20)]) == [(0, 100)]


def test_normalise_nested_span_given_first():
    assert date_ranges.normalise([(10, 20), (0, 100)]) == [(0, 100)]


def test_normalise_collapses_duplicates():
    assert date_ranges.normalise([(2, 4), (2, 4), (2, 4)]) == [(2, 4)]


def test_normalise_chain_of_overlaps():
    assert date_ranges.normalise([(0, 2), (1, 4), (3, 9), (9, 11)]) == [(0, 11)]


def test_normalise_handles_negative_coordinates():
    assert date_ranges.normalise([(-5, -1), (-2, 3)]) == [(-5, 3)]


def test_normalise_does_not_modify_input_list():
    original = [(5, 7), (1, 3), (2, 2)]
    snapshot = list(original)
    date_ranges.normalise(original)
    assert original == snapshot


def test_normalise_returns_new_list_object():
    original = [(1, 2)]
    result = date_ranges.normalise(original)
    assert result is not original
    result.append((100, 200))
    assert original == [(1, 2)]


def test_normalise_accepts_a_generator():
    gen = ((i, i + 2) for i in (0, 4, 1))
    assert date_ranges.normalise(gen) == [(0, 3), (4, 6)]


def test_normalise_accepts_a_tuple_of_lists():
    assert date_ranges.normalise(([1, 4], [4, 6])) == [(1, 6)]


def test_normalise_returns_list_of_tuples():
    result = date_ranges.normalise([[1, 4], [10, 12]])
    assert result == [(1, 4), (10, 12)]
    assert all(isinstance(item, tuple) for item in result)


def test_normalise_output_is_itself_normalised():
    spans = [(9, 12), (0, 3), (2, 5), (5, 5), (20, 30), (25, 26)]
    once = date_ranges.normalise(spans)
    assert_normalised(once)
    assert date_ranges.normalise(once) == once


def test_normalise_preserves_covered_points():
    spans = [(0, 4), (2, 9), (11, 13), (13, 15), (20, 20)]
    assert to_ints(date_ranges.normalise(spans)) == to_ints(spans)


# --------------------------------------------------------------------------
# subtract
# --------------------------------------------------------------------------

def test_subtract_no_holes():
    assert date_ranges.subtract([(1, 5)], []) == [(1, 5)]


def test_subtract_from_nothing():
    assert date_ranges.subtract([], [(1, 5)]) == []


def test_subtract_hole_covering_everything():
    assert date_ranges.subtract([(2, 5)], [(0, 10)]) == []


def test_subtract_exact_hole():
    assert date_ranges.subtract([(2, 5)], [(2, 5)]) == []


def test_subtract_hole_in_the_middle_splits():
    assert date_ranges.subtract([(0, 10)], [(4, 6)]) == [(0, 4), (6, 10)]


def test_subtract_hole_at_the_start():
    assert date_ranges.subtract([(0, 10)], [(0, 3)]) == [(3, 10)]


def test_subtract_hole_overlapping_the_start():
    assert date_ranges.subtract([(0, 10)], [(-5, 3)]) == [(3, 10)]


def test_subtract_hole_at_the_end():
    assert date_ranges.subtract([(0, 10)], [(7, 10)]) == [(0, 7)]


def test_subtract_hole_overlapping_the_end():
    assert date_ranges.subtract([(0, 10)], [(7, 99)]) == [(0, 7)]


def test_subtract_hole_entirely_before():
    assert date_ranges.subtract([(10, 20)], [(0, 5)]) == [(10, 20)]


def test_subtract_hole_entirely_after():
    assert date_ranges.subtract([(10, 20)], [(30, 40)]) == [(10, 20)]


def test_subtract_hole_touching_the_end_is_a_no_op():
    assert date_ranges.subtract([(0, 10)], [(10, 20)]) == [(0, 10)]


def test_subtract_hole_touching_the_start_is_a_no_op():
    assert date_ranges.subtract([(10, 20)], [(0, 10)]) == [(10, 20)]


def test_subtract_empty_hole_is_ignored():
    assert date_ranges.subtract([(0, 10)], [(5, 5)]) == [(0, 10)]


def test_subtract_reversed_hole_is_ignored():
    assert date_ranges.subtract([(0, 10)], [(8, 2)]) == [(0, 10)]


def test_subtract_multiple_holes():
    assert date_ranges.subtract([(0, 20)], [(2, 4), (10, 12)]) == [
        (0, 2),
        (4, 10),
        (12, 20),
    ]


def test_subtract_overlapping_holes_are_merged_first():
    assert date_ranges.subtract([(0, 20)], [(5, 10), (8, 15)]) == [(0, 5), (15, 20)]


def test_subtract_touching_holes_are_merged_first():
    assert date_ranges.subtract([(0, 20)], [(5, 10), (10, 15)]) == [(0, 5), (15, 20)]


def test_subtract_hole_spanning_several_spans():
    spans = [(0, 5), (10, 15), (20, 25)]
    assert date_ranges.subtract(spans, [(3, 22)]) == [(0, 3), (22, 25)]


def test_subtract_normalises_the_spans_argument():
    assert date_ranges.subtract([(5, 10), (0, 6), (3, 3)], [(2, 4)]) == [
        (0, 2),
        (4, 10),
    ]


def test_subtract_result_is_normalised():
    result = date_ranges.subtract([(0, 30), (40, 50)], [(5, 6), (6, 9), (45, 60)])
    assert_normalised(result)


def test_subtract_negative_coordinates():
    assert date_ranges.subtract([(-10, 10)], [(-2, 2)]) == [(-10, -2), (2, 10)]


def test_subtract_does_not_modify_inputs():
    spans = [(0, 10), (20, 30)]
    holes = [(5, 6)]
    spans_snapshot = list(spans)
    holes_snapshot = list(holes)
    date_ranges.subtract(spans, holes)
    assert spans == spans_snapshot
    assert holes == holes_snapshot


def test_subtract_accepts_generators():
    spans = ((0, 10),)
    holes = ((x, x + 1) for x in (2, 5))
    assert date_ranges.subtract(spans, holes) == [(0, 2), (3, 5), (6, 10)]


def test_subtract_is_idempotent():
    spans = [(0, 30), (40, 60)]
    holes = [(5, 12), (25, 45)]
    once = date_ranges.subtract(spans, holes)
    twice = date_ranges.subtract(once, holes)
    assert once == twice


def test_subtract_matches_set_model():
    spans = [(0, 7), (5, 9), (14, 20)]
    holes = [(3, 4), (8, 16)]
    assert to_ints(date_ranges.subtract(spans, holes)) == to_ints(spans) - to_ints(holes)


def test_subtract_hole_order_does_not_matter():
    spans = [(0, 40)]
    holes = [(30, 33), (2, 5), (12, 20)]
    assert date_ranges.subtract(spans, holes) == date_ranges.subtract(
        spans, list(reversed(holes))
    )


# --------------------------------------------------------------------------
# total_length
# --------------------------------------------------------------------------

def test_total_length_empty():
    assert date_ranges.total_length([]) == 0


def test_total_length_single_span():
    assert date_ranges.total_length([(3, 10)]) == 7


def test_total_length_ignores_empty_spans():
    assert date_ranges.total_length([(3, 3), (10, 4)]) == 0


def test_total_length_counts_overlap_once():
    assert date_ranges.total_length([(0, 10), (5, 15)]) == 15


def test_total_length_touching_spans():
    assert date_ranges.total_length([(0, 5), (5, 9)]) == 9


def test_total_length_disjoint_spans():
    assert date_ranges.total_length([(0, 2), (10, 13)]) == 5


def test_total_length_negative_coordinates():
    assert date_ranges.total_length([(-4, -1)]) == 3


def test_total_length_of_nested_spans():
    assert date_ranges.total_length([(0, 100), (10, 20), (30, 40)]) == 100


def test_total_length_does_not_modify_input():
    spans = [(0, 5), (2, 7)]
    snapshot = list(spans)
    date_ranges.total_length(spans)
    assert spans == snapshot


def test_total_length_after_subtract():
    spans = [(0, 100)]
    holes = [(10, 20), (30, 35)]
    assert date_ranges.total_length(date_ranges.subtract(spans, holes)) == 85


def test_total_length_equals_number_of_covered_integers():
    spans = [(0, 4), (3, 11), (20, 21), (21, 25)]
    assert date_ranges.total_length(spans) == len(to_ints(spans))


# --------------------------------------------------------------------------
# randomised cross-checks against a set model
# --------------------------------------------------------------------------

def _random_spans(rng, count, low=-12, high=12):
    spans = []
    for _ in range(count):
        a = rng.randint(low, high)
        b = rng.randint(low, high)
        spans.append((a, b))
    return spans


def test_random_normalise_matches_set_model():
    rng = random.Random(1234)
    for _ in range(200):
        spans = _random_spans(rng, rng.randint(0, 6))
        result = date_ranges.normalise(spans)
        assert_normalised(result)
        assert to_ints(result) == to_ints(s for s in spans if s[0] < s[1])


def test_random_subtract_matches_set_model():
    rng = random.Random(4321)
    for _ in range(200):
        spans = _random_spans(rng, rng.randint(0, 5))
        holes = _random_spans(rng, rng.randint(0, 5))
        result = date_ranges.subtract(spans, holes)
        assert_normalised(result)
        expected = to_ints(s for s in spans if s[0] < s[1]) - to_ints(
            h for h in holes if h[0] < h[1]
        )
        assert to_ints(result) == expected


def test_random_total_length_matches_set_model():
    rng = random.Random(999)
    for _ in range(200):
        spans = _random_spans(rng, rng.randint(0, 6))
        expected = len(to_ints(s for s in spans if s[0] < s[1]))
        assert date_ranges.total_length(spans) == expected


def test_random_subtract_then_add_back_lengths():
    rng = random.Random(77)
    for _ in range(100):
        spans = _random_spans(rng, rng.randint(1, 4))
        holes = _random_spans(rng, rng.randint(1, 4))
        remaining = date_ranges.total_length(date_ranges.subtract(spans, holes))
        removed = len(
            to_ints(s for s in spans if s[0] < s[1])
            & to_ints(h for h in holes if h[0] < h[1])
        )
        assert remaining + removed == date_ranges.total_length(spans)


# --------------------------------------------------------------------------
# error behaviour
# --------------------------------------------------------------------------

def test_normalise_rejects_wrong_arity_pairs():
    with pytest.raises(ValueError):
        date_ranges.normalise([(1, 2, 3)])


def test_normalise_rejects_non_iterable():
    with pytest.raises(TypeError):
        date_ranges.normalise(5)


def test_total_length_rejects_non_iterable():
    with pytest.raises(TypeError):
        date_ranges.total_length(None)