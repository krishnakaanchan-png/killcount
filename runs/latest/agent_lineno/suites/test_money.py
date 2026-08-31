import pytest

import money


def test_simple_even_split_no_remainder():
    assert money.allocate(9, [1, 1, 1]) == [3, 3, 3]


def test_zero_total_gives_zeros():
    assert money.allocate(0, [1, 2, 3]) == [0, 0, 0]


def test_single_weight_gets_everything():
    assert money.allocate(7, [5]) == [7]


def test_leftover_goes_to_largest_remainder():
    # denom 6: bases 1,3,5 remainders 4,2,0 -> leftover 1 to index 0
    assert money.allocate(10, [1, 2, 3]) == [2, 3, 5]


def test_two_leftovers_go_in_descending_remainder_order():
    # denom 7: bases 1,2,5 remainders 3,6,5 -> leftover 2 to idx 1 then idx 2
    assert money.allocate(10, [1, 2, 4]) == [1, 3, 6]


def test_ties_broken_by_lower_index():
    assert money.allocate(5, [1, 1, 1, 1]) == [2, 1, 1, 1]


def test_many_ties_fill_earliest_indices():
    assert money.allocate(10, [1] * 7) == [2, 2, 2, 1, 1, 1, 1]


def test_one_unit_across_three_shares():
    assert money.allocate(1, [1, 1, 1]) == [1, 0, 0]


def test_zero_weight_receives_nothing():
    assert money.allocate(10, [0, 1]) == [0, 10]


def test_zero_weight_in_middle():
    # denom 3: bases 3,0,6 remainders 1,0,2 -> leftover 1 to index 2
    assert money.allocate(10, [1, 0, 2]) == [3, 0, 7]


def test_unequal_weights_exact_division():
    assert money.allocate(100, [1, 3]) == [25, 75]


def test_negative_total_equal_weights():
    assert money.allocate(-10, [1, 1, 1]) == [-3, -3, -4]


def test_negative_total_unequal_weights():
    assert money.allocate(-10, [1, 2, 3]) == [-2, -3, -5]


def test_negative_total_sums_exactly():
    result = money.allocate(-1, [1, 1, 1])
    assert result == [0, 0, -1]
    assert sum(result) == -1


def test_large_amount_precision():
    result = money.allocate(10 ** 12 + 1, [1, 1, 1])
    assert sum(result) == 10 ** 12 + 1
    assert result == [333333333334, 333333333334, 333333333333]


def test_weights_as_tuple():
    assert money.allocate(10, (1, 2, 3)) == [2, 3, 5]


def test_sum_is_preserved_over_many_cases():
    for total in range(-20, 21):
        for weights in ([1, 1, 1], [1, 2, 3], [3, 1, 1, 5], [7], [0, 5, 2]):
            result = money.allocate(total, weights)
            assert sum(result) == total
            assert len(result) == len(weights)
            assert all(isinstance(x, int) for x in result)


def test_shares_never_exceed_floor_plus_one():
    weights = [1, 2, 4, 8]
    denom = sum(weights)
    total = 37
    result = money.allocate(total, weights)
    for share, w in zip(result, weights):
        base = (total * w) // denom
        assert share in (base, base + 1)


def test_empty_weights_raises():
    with pytest.raises(ValueError, match="empty"):
        money.allocate(10, [])


def test_empty_tuple_weights_raises():
    with pytest.raises(ValueError, match="empty"):
        money.allocate(10, ())


def test_negative_weight_raises():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [-1, 1])


def test_negative_weight_alone_raises():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [-3])


def test_negative_weight_at_end_raises():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [1, 2, -1])


def test_all_zero_weights_raises():
    with pytest.raises(ValueError, match="zero"):
        money.allocate(10, [0, 0])


def test_single_zero_weight_raises():
    with pytest.raises(ValueError, match="zero"):
        money.allocate(10, [0])


def test_split_evenly_exact():
    assert money.split_evenly(10, 5) == [2, 2, 2, 2, 2]


def test_split_evenly_with_remainder_favours_earlier():
    assert money.split_evenly(10, 3) == [4, 3, 3]


def test_split_evenly_remainder_two():
    assert money.split_evenly(11, 3) == [4, 4, 3]


def test_split_evenly_one_share():
    assert money.split_evenly(10, 1) == [10]


def test_split_evenly_two_shares_odd_total():
    assert money.split_evenly(7, 2) == [4, 3]


def test_split_evenly_negative_total():
    result = money.split_evenly(-7, 2)
    assert result == [-3, -4]
    assert sum(result) == -7


def test_split_evenly_zero_total():
    assert money.split_evenly(0, 4) == [0, 0, 0, 0]


def test_split_evenly_total_smaller_than_n():
    assert money.split_evenly(2, 5) == [1, 1, 0, 0, 0]


def test_split_evenly_rejects_zero():
    with pytest.raises(ValueError, match="at least 1"):
        money.split_evenly(10, 0)


def test_split_evenly_rejects_negative():
    with pytest.raises(ValueError, match="at least 1"):
        money.split_evenly(10, -2)