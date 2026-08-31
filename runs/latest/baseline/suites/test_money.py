"""Test suite for money.py"""

import math

import pytest

import money


SPEC_VIOLATIONS = []


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def expected_allocation(total, weights):
    """Reference implementation straight from the docstring."""
    denom = sum(weights)
    bases = [(total * w) // denom for w in weights]
    remainders = [(total * w) - b * denom for w, b in zip(weights, bases)]
    leftover = total - sum(bases)
    order = sorted(range(len(weights)), key=lambda i: (-remainders[i], i))
    result = list(bases)
    for i in order[:leftover]:
        result[i] += 1
    return result


def check_invariants(total, weights):
    got = money.allocate(total, weights)
    denom = sum(weights)
    assert isinstance(got, list)
    assert len(got) == len(weights)
    assert all(isinstance(x, int) for x in got)
    assert sum(got) == total
    for w, share in zip(weights, got):
        base = (total * w) // denom
        assert share in (base, base + 1)
    assert got == expected_allocation(total, weights)
    return got


# --------------------------------------------------------------------------
# allocate: basic behaviour
# --------------------------------------------------------------------------

def test_allocate_exact_division():
    assert money.allocate(100, [1, 1, 1, 1]) == [25, 25, 25, 25]


def test_allocate_single_weight_gets_everything():
    assert money.allocate(37, [5]) == [37]


def test_allocate_single_weight_negative_total():
    assert money.allocate(-37, [5]) == [-37]


def test_allocate_zero_total_gives_all_zeros():
    assert money.allocate(0, [1, 2, 3, 4]) == [0, 0, 0, 0]


def test_allocate_simple_remainder_goes_to_earlier_shares():
    assert money.allocate(10, [1, 1, 1]) == [4, 3, 3]


def test_allocate_two_leftover_units():
    assert money.allocate(6, [1, 1, 1, 1]) == [2, 2, 1, 1]


def test_allocate_weighted_example():
    # 7 across 1:2:3 -> bases 1,2,3 remainders 1,2,3 -> last one gets the unit
    assert money.allocate(7, [1, 2, 3]) == [1, 2, 4]


def test_allocate_proportional_weights():
    assert money.allocate(100, [1, 3]) == [25, 75]


def test_allocate_sums_to_total_various():
    weight_sets = [
        [1],
        [1, 1],
        [1, 2],
        [2, 1],
        [1, 1, 1],
        [1, 2, 3],
        [3, 2, 1],
        [5, 5, 5, 5, 5],
        [7, 11, 13],
        [1, 0, 1],
        [0, 0, 4],
        [100, 1],
    ]
    for weights in weight_sets:
        for total in range(-25, 26):
            got = check_invariants(total, weights)
            assert sum(got) == total


def test_allocate_large_numbers():
    total = 10 ** 12 + 7
    weights = [3, 5, 7, 11]
    got = check_invariants(total, weights)
    assert sum(got) == total


# --------------------------------------------------------------------------
# allocate: tie-breaking
# --------------------------------------------------------------------------

def test_allocate_tie_broken_by_lower_index():
    # 10 across 3:1 -> 7.5 and 2.5, tie on remainder -> index 0 wins
    assert money.allocate(10, [3, 1]) == [8, 2]


def test_allocate_tie_among_equal_weights():
    assert money.allocate(5, [1, 1, 1, 1]) == [2, 1, 1, 1]


def test_allocate_tie_prefers_lower_index_even_with_bigger_later_weight():
    # weights 2 and 6 with total 5: bases 1 and 3, remainders 2 and 6
    assert money.allocate(5, [2, 6]) == [1, 4]


def test_allocate_partial_tie_group():
    # bases 3,1,1 remainders 0,2,2 -> the two ties, lower index first
    got = money.allocate(7, [3, 1, 1])
    assert got == [4, 2, 1]
    assert sum(got) == 7


# --------------------------------------------------------------------------
# allocate: negative totals
# --------------------------------------------------------------------------

def test_allocate_negative_total_even_split():
    assert money.allocate(-10, [1, 1, 1]) == [-3, -3, -4]


def test_allocate_negative_total_weighted():
    assert money.allocate(-7, [1, 2, 3]) == [-1, -2, -4]


def test_allocate_negative_total_sums_exactly():
    for total in (-1, -2, -99, -1000, -7):
        for weights in ([1, 1], [1, 2, 3], [4, 4, 4, 1]):
            assert sum(money.allocate(total, weights)) == total


def test_allocate_negative_total_uses_floor_bases():
    weights = [1, 2, 3]
    total = -7
    denom = sum(weights)
    got = money.allocate(total, weights)
    for w, share in zip(weights, got):
        assert share in (math.floor(total * w / denom),
                         math.floor(total * w / denom) + 1)


# --------------------------------------------------------------------------
# allocate: zero weights
# --------------------------------------------------------------------------

def test_allocate_zero_weight_receives_nothing():
    assert money.allocate(10, [0, 1, 1]) == [0, 5, 5]


def test_allocate_zero_weight_never_gets_leftover():
    for total in range(-15, 16):
        got = money.allocate(total, [0, 1, 1, 0, 1])
        assert got[0] == 0
        assert got[3] == 0
        assert sum(got) == total


def test_allocate_mostly_zero_weights():
    assert money.allocate(13, [0, 0, 1]) == [0, 0, 13]


# --------------------------------------------------------------------------
# allocate: error handling
# --------------------------------------------------------------------------

def test_allocate_empty_list_raises():
    with pytest.raises(ValueError):
        money.allocate(10, [])


def test_allocate_empty_tuple_raises():
    with pytest.raises(ValueError):
        money.allocate(10, ())


def test_allocate_empty_message_mentions_empty():
    with pytest.raises(ValueError, match="empty"):
        money.allocate(10, [])


def test_allocate_negative_weight_raises():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [1, -1, 2])


def test_allocate_negative_weight_first_position_raises():
    with pytest.raises(ValueError):
        money.allocate(10, [-5])


def test_allocate_all_zero_weights_raises():
    with pytest.raises(ValueError, match="zero"):
        money.allocate(10, [0, 0, 0])


def test_allocate_single_zero_weight_raises():
    with pytest.raises(ValueError):
        money.allocate(0, [0])


def test_allocate_empty_check_precedes_other_checks():
    # An empty sequence sums to zero too; the empty message must win.
    with pytest.raises(ValueError, match="empty"):
        money.allocate(0, [])


def test_allocate_negative_check_precedes_zero_sum_check():
    # [-1, 1] sums to zero but also contains a negative weight.
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [-1, 1])


# --------------------------------------------------------------------------
# allocate: misc contracts
# --------------------------------------------------------------------------

def test_allocate_does_not_mutate_weights():
    weights = [1, 2, 3]
    snapshot = list(weights)
    money.allocate(100, weights)
    assert weights == snapshot


def test_allocate_accepts_tuple_weights():
    assert money.allocate(10, (1, 1, 1)) == [4, 3, 3]


def test_allocate_returns_new_list_each_call():
    a = money.allocate(10, [1, 1])
    b = money.allocate(10, [1, 1])
    assert a == b
    assert a is not b


def test_allocate_scaling_weights_does_not_change_result():
    for total in (-13, 0, 1, 101):
        base = money.allocate(total, [1, 2, 3])
        assert money.allocate(total, [10, 20, 30]) == base
        assert money.allocate(total, [2, 4, 6]) == base


def test_allocate_number_of_bumped_shares_equals_leftover():
    weights = [1, 2, 3, 4, 5]
    denom = sum(weights)
    for total in range(-20, 21):
        got = money.allocate(total, weights)
        bases = [(total * w) // denom for w in weights]
        bumped = sum(1 for g, b in zip(got, bases) if g == b + 1)
        assert bumped == total - sum(bases)


def test_allocate_shares_ordered_by_weight_within_one_unit():
    # A larger weight never receives less than a smaller weight (positive total)
    got = money.allocate(1000, [1, 2, 3, 4])
    assert got == sorted(got)
    assert sum(got) == 1000


# --------------------------------------------------------------------------
# split_evenly
# --------------------------------------------------------------------------

def test_split_evenly_exact():
    assert money.split_evenly(10, 5) == [2, 2, 2, 2, 2]


def test_split_evenly_with_remainder_earlier_shares_get_extra():
    assert money.split_evenly(10, 3) == [4, 3, 3]


def test_split_evenly_remainder_two():
    assert money.split_evenly(11, 3) == [4, 4, 3]


def test_split_evenly_one_share():
    assert money.split_evenly(7, 1) == [7]
    assert money.split_evenly(-7, 1) == [-7]
    assert money.split_evenly(0, 1) == [0]


def test_split_evenly_zero_total():
    assert money.split_evenly(0, 4) == [0, 0, 0, 0]


def test_split_evenly_total_smaller_than_n():
    assert money.split_evenly(2, 5) == [1, 1, 0, 0, 0]


def test_split_evenly_length_and_sum():
    for n in range(1, 12):
        for total in range(-30, 31):
            got = money.split_evenly(total, n)
            assert len(got) == n
            assert sum(got) == total


def test_split_evenly_shares_differ_by_at_most_one():
    for n in range(1, 12):
        for total in range(-30, 31):
            got = money.split_evenly(total, n)
            assert max(got) - min(got) <= 1


def test_split_evenly_is_non_increasing():
    for n in range(1, 10):
        for total in range(-20, 21):
            got = money.split_evenly(total, n)
            assert got == sorted(got, reverse=True)


def test_split_evenly_matches_allocate_with_unit_weights():
    for n in (1, 2, 3, 7):
        for total in (-11, -1, 0, 1, 5, 100):
            assert money.split_evenly(total, n) == money.allocate(total, [1] * n)


def test_split_evenly_negative_total():
    assert money.split_evenly(-10, 3) == [-3, -3, -4]


def test_split_evenly_negative_total_exact():
    assert money.split_evenly(-9, 3) == [-3, -3, -3]


def test_split_evenly_rejects_zero():
    with pytest.raises(ValueError, match="at least 1"):
        money.split_evenly(10, 0)


def test_split_evenly_rejects_negative_n():
    with pytest.raises(ValueError):
        money.split_evenly(10, -3)


def test_split_evenly_large():
    got = money.split_evenly(10 ** 9 + 1, 3)
    assert sum(got) == 10 ** 9 + 1
    assert len(got) == 3
    assert max(got) - min(got) <= 1


def test_split_evenly_returns_ints():
    got = money.split_evenly(10, 4)
    assert all(isinstance(x, int) for x in got)