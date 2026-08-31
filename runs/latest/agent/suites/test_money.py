import pytest

import money


def test_basic_even_split_exact():
    assert money.allocate(9, [1, 1, 1]) == [3, 3, 3]


def test_largest_remainder_gets_extra_unit():
    # 10/3 -> base 3 each, all remainders tie, lowest index wins
    assert money.allocate(10, [1, 1, 1]) == [4, 3, 3]


def test_two_leftover_units_go_to_first_two_on_tie():
    assert money.allocate(11, [1, 1, 1]) == [4, 4, 3]


def test_single_leftover_unit_tie_lowest_index():
    assert money.allocate(1, [1, 1, 1]) == [1, 0, 0]
    assert money.allocate(1, [1, 1]) == [1, 0]
    assert money.allocate(2, [1, 1, 1]) == [1, 1, 0]


def test_distinct_remainders_largest_wins():
    # denom 7: scaled 100,200,400 -> bases 14,28,57; remainders 2,4,1
    assert money.allocate(100, [1, 2, 4]) == [14, 29, 57]


def test_two_leftovers_all_remainders_distinct():
    # denom 7: scaled 3,6,12 -> bases 0,0,1 (sum 1); remainders 3,6,5
    # leftover 2 -> index 1 (rem 6) then index 2 (rem 5)
    assert money.allocate(3, [1, 2, 4]) == [0, 1, 2]


def test_two_leftovers_with_partial_tie():
    # denom 5: scaled 8,8,24 -> bases 1,1,4 (sum 6); remainders 3,3,4
    # leftover 2 -> index 2 (rem 4) then index 0 (tie on 3, lower index)
    assert money.allocate(8, [1, 1, 3]) == [2, 1, 5]


def test_unequal_weights_no_leftover():
    assert money.allocate(100, [1, 4]) == [20, 80]


def test_total_zero():
    assert money.allocate(0, [1, 2, 3]) == [0, 0, 0]


def test_zero_weight_is_allowed_and_gets_nothing():
    assert money.allocate(10, [0, 1]) == [0, 10]
    assert money.allocate(10, [1, 0, 1]) == [5, 0, 5]


def test_zero_weight_still_participates_in_remainder_order():
    # denom 3: zero-weight share has remainder 0, never wins a leftover
    assert money.allocate(4, [0, 1, 2]) == [0, 1, 3]


def test_single_weight_gets_everything():
    assert money.allocate(37, [5]) == [37]
    assert money.allocate(-37, [5]) == [-37]


def test_negative_total_ties():
    result = money.allocate(-10, [1, 1, 1])
    assert result == [-3, -3, -4]
    assert sum(result) == -10


def test_negative_total_distinct_remainders():
    # denom 7: bases -15,-29,-58 (sum -102); remainders 5,3,6
    result = money.allocate(-100, [1, 2, 4])
    assert result == [-14, -29, -57]
    assert sum(result) == -100


def test_negative_total_no_leftover():
    assert money.allocate(-100, [1, 4]) == [-20, -80]


def test_many_shares_leftover_goes_to_prefix():
    assert money.allocate(7, [1] * 10) == [1] * 7 + [0] * 3


def test_large_weights_scale_invariant():
    assert money.allocate(100, [1, 2, 4]) == money.allocate(100, [10, 20, 40])


def test_sum_is_exact_over_many_cases():
    weight_sets = [[1], [1, 1], [1, 2], [3, 1, 1], [7, 11, 13], [0, 5, 5], [1] * 7]
    for weights in weight_sets:
        for total in range(-25, 26):
            shares = money.allocate(total, weights)
            assert len(shares) == len(weights)
            assert all(isinstance(s, int) for s in shares)
            assert sum(shares) == total


def test_each_share_within_one_of_exact_value():
    weights = [7, 11, 13, 2]
    denom = sum(weights)
    for total in (-101, -1, 0, 1, 101, 1000):
        shares = money.allocate(total, weights)
        for share, w in zip(shares, weights):
            exact = total * w / denom
            assert abs(share - exact) < 1


def test_empty_weights_raises():
    with pytest.raises(ValueError, match="empty"):
        money.allocate(10, [])


def test_negative_weight_raises():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [1, -1, 1])
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [-1])
    with pytest.raises(ValueError, match="negative"):
        money.allocate(-10, [2, -3])


def test_negative_weight_checked_before_sum():
    # sums to zero AND contains a negative -> negative message wins
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [1, -1])


def test_weights_summing_to_zero_raises():
    with pytest.raises(ValueError, match="sum to zero"):
        money.allocate(10, [0, 0])
    with pytest.raises(ValueError, match="sum to zero"):
        money.allocate(0, [0])


def test_weights_not_mutated():
    weights = [1, 2, 4]
    money.allocate(100, weights)
    assert weights == [1, 2, 4]


def test_split_evenly_exact():
    assert money.split_evenly(9, 3) == [3, 3, 3]


def test_split_evenly_extras_to_earlier_shares():
    assert money.split_evenly(10, 3) == [4, 3, 3]
    assert money.split_evenly(11, 3) == [4, 4, 3]
    assert money.split_evenly(7, 4) == [2, 2, 2, 1]


def test_split_evenly_one_share():
    assert money.split_evenly(10, 1) == [10]
    assert money.split_evenly(-10, 1) == [-10]


def test_split_evenly_length_and_sum():
    for n in range(1, 8):
        for total in (-13, -1, 0, 1, 13, 100):
            shares = money.split_evenly(total, n)
            assert len(shares) == n
            assert sum(shares) == total
            assert max(shares) - min(shares) <= 1


def test_split_evenly_negative_total():
    assert money.split_evenly(-10, 3) == [-3, -3, -4]


def test_split_evenly_zero_raises():
    with pytest.raises(ValueError, match="n must be at least 1"):
        money.split_evenly(10, 0)


def test_split_evenly_negative_n_raises():
    with pytest.raises(ValueError, match="n must be at least 1"):
        money.split_evenly(10, -3)