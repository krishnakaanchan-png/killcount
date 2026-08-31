import pytest

import money


def reference(total, weights):
    """Independent restatement of the documented rule."""
    denom = sum(weights)
    base = [total * w // denom for w in weights]
    leftover = total - sum(base)
    order = sorted(
        range(len(weights)),
        key=lambda i: (-(total * weights[i] - base[i] * denom), i),
    )
    for k in range(leftover):
        base[order[k]] += 1
    return base


# ---------------------------------------------------------------- allocate ---


def test_allocate_equal_weights_extras_go_first():
    assert money.allocate(100, [1, 1, 1]) == [34, 33, 33]


def test_allocate_exact_division():
    assert money.allocate(99, [1, 1, 1]) == [33, 33, 33]


def test_allocate_distinct_weights():
    assert money.allocate(10, [1, 2, 3]) == [2, 3, 5]


def test_allocate_single_unit_goes_to_first_share():
    assert money.allocate(1, [1, 1, 1]) == [1, 0, 0]


def test_allocate_largest_remainder_wins_over_index_order():
    # remainders are 3 and 1 -> index 0 wins; ascending order would pick index 1
    assert money.allocate(5, [3, 1]) == [4, 1]


def test_allocate_remainder_priority_not_weight_priority():
    # denom 6: bases 1,3,5 ; remainders 4,2,0 -> the single extra unit is index 0
    result = money.allocate(10, [1, 2, 3])
    assert result[0] == 2
    assert result[2] == 5


def test_allocate_ties_broken_by_lower_index():
    assert money.allocate(10, [1, 1, 1, 1]) == [3, 3, 2, 2]


def test_allocate_ties_broken_by_lower_index_more_extras():
    assert money.allocate(7, [1, 1, 1, 1, 1]) == [2, 2, 1, 1, 1]


def test_allocate_single_weight_takes_everything():
    assert money.allocate(7, [5]) == [7]
    assert money.allocate(-7, [5]) == [-7]
    assert money.allocate(0, [5]) == [0]


def test_allocate_zero_total():
    assert money.allocate(0, [1, 2, 3]) == [0, 0, 0]


def test_allocate_zero_weight_gets_nothing():
    assert money.allocate(7, [0, 3]) == [0, 7]
    assert money.allocate(5, [0, 0, 1]) == [0, 0, 5]
    assert money.allocate(10, [0, 1, 1, 1]) == [0, 4, 3, 3]


def test_allocate_negative_total_equal_weights():
    result = money.allocate(-10, [1, 1, 1])
    assert result == [-3, -3, -4]
    assert sum(result) == -10


def test_allocate_negative_total_distinct_weights():
    result = money.allocate(-10, [1, 2, 3])
    assert result == [-2, -3, -5]
    assert sum(result) == -10


def test_allocate_negative_total_single_unit():
    assert money.allocate(-1, [1, 1]) == [0, -1]


def test_allocate_large_values():
    result = money.allocate(1000000007, [1, 1, 1])
    assert result == [333333336, 333333336, 333333335]
    assert sum(result) == 1000000007


def test_allocate_large_weights():
    result = money.allocate(101, [1000000, 1000000, 1000001])
    assert sum(result) == 101
    assert all(33 <= s <= 35 for s in result)


def test_allocate_returns_plain_ints():
    result = money.allocate(10, [1, 2, 3])
    assert isinstance(result, list)
    for share in result:
        assert type(share) is int


def test_allocate_result_length_matches_weights():
    for n in range(1, 8):
        assert len(money.allocate(13, list(range(1, n + 1)))) == n


def test_allocate_does_not_mutate_weights():
    weights = [1, 2, 3]
    money.allocate(10, weights)
    assert weights == [1, 2, 3]


def test_allocate_sum_is_exact_over_many_cases():
    weight_sets = [
        [1],
        [1, 1],
        [1, 2],
        [2, 1],
        [1, 1, 1],
        [1, 2, 3],
        [3, 2, 1],
        [0, 1, 2],
        [5, 5, 5, 5],
        [7, 1, 1, 1, 1],
        [0, 0, 4],
    ]
    for weights in weight_sets:
        for total in range(-25, 26):
            assert sum(money.allocate(total, weights)) == total


def test_allocate_matches_reference_over_many_cases():
    weight_sets = [
        [1],
        [1, 1],
        [1, 2],
        [2, 1],
        [1, 1, 1],
        [1, 2, 3],
        [3, 2, 1],
        [0, 1, 2],
        [5, 5, 5, 5],
        [7, 1, 1, 1, 1],
        [0, 0, 4],
        [10, 3],
    ]
    for weights in weight_sets:
        for total in range(-17, 18):
            assert money.allocate(total, weights) == reference(total, weights)


def test_allocate_each_share_is_floor_or_floor_plus_one():
    weights = [1, 2, 3, 4]
    denom = sum(weights)
    for total in range(-20, 21):
        result = money.allocate(total, weights)
        for share, w in zip(result, weights):
            floor_share = total * w // denom
            assert share in (floor_share, floor_share + 1)


def test_allocate_extras_count_equals_leftover():
    weights = [1, 1, 1, 1, 1, 1, 1]
    denom = sum(weights)
    for total in range(-30, 31):
        result = money.allocate(total, weights)
        extras = sum(
            1 for share, w in zip(result, weights) if share != total * w // denom
        )
        assert extras == total - sum(total * w // denom for w in weights)
        assert 0 <= extras < len(weights)


def test_allocate_bigger_weight_never_gets_less_when_sorted_desc():
    weights = [9, 5, 5, 1]
    for total in range(0, 40):
        result = money.allocate(total, weights)
        assert result[0] >= result[1] >= result[3]


def test_allocate_empty_weights_raises():
    with pytest.raises(ValueError, match="empty"):
        money.allocate(10, [])


def test_allocate_empty_tuple_weights_raises():
    with pytest.raises(ValueError, match="empty"):
        money.allocate(10, ())


def test_allocate_negative_weight_raises():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [1, -1, 2])


def test_allocate_negative_weight_first_position_raises():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [-5])


def test_allocate_negative_weight_checked_before_zero_sum():
    with pytest.raises(ValueError, match="negative"):
        money.allocate(10, [-1, 1])


def test_allocate_zero_sum_weights_raises():
    with pytest.raises(ValueError, match="zero"):
        money.allocate(10, [0, 0])


def test_allocate_single_zero_weight_raises():
    with pytest.raises(ValueError, match="zero"):
        money.allocate(0, [0])


def test_allocate_accepts_tuple_of_weights():
    assert money.allocate(100, (1, 1, 1)) == [34, 33, 33]


# ----------------------------------------------------------- split_evenly ---


def test_split_evenly_uneven():
    assert money.split_evenly(10, 3) == [4, 3, 3]


def test_split_evenly_even():
    assert money.split_evenly(9, 3) == [3, 3, 3]


def test_split_evenly_one_share():
    assert money.split_evenly(5, 1) == [5]
    assert money.split_evenly(-5, 1) == [-5]


def test_split_evenly_extras_to_earlier_shares():
    assert money.split_evenly(10, 4) == [3, 3, 2, 2]
    assert money.split_evenly(11, 4) == [3, 3, 3, 2]


def test_split_evenly_zero_total():
    assert money.split_evenly(0, 4) == [0, 0, 0, 0]


def test_split_evenly_more_shares_than_units():
    assert money.split_evenly(2, 5) == [1, 1, 0, 0, 0]


def test_split_evenly_negative_total():
    result = money.split_evenly(-10, 3)
    assert result == [-3, -3, -4]
    assert sum(result) == -10


def test_split_evenly_length_and_sum():
    for n in range(1, 12):
        for total in range(-20, 21):
            result = money.split_evenly(total, n)
            assert len(result) == n
            assert sum(result) == total
            assert max(result) - min(result) <= 1


def test_split_evenly_matches_allocate_with_unit_weights():
    for n in range(1, 8):
        for total in (-13, -1, 0, 1, 7, 100):
            assert money.split_evenly(total, n) == money.allocate(total, [1] * n)


def test_split_evenly_rejects_zero():
    with pytest.raises(ValueError, match="at least 1"):
        money.split_evenly(10, 0)


def test_split_evenly_rejects_negative():
    with pytest.raises(ValueError, match="at least 1"):
        money.split_evenly(10, -3)