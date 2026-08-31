"""Tests for rate_limiter.TokenBucket."""

import pytest

import rate_limiter


SPEC_VIOLATIONS = [
    "wait_time: the class docstring promises that `allow` is the only method "
    "that advances time, but wait_time also calls _refill, mutating "
    "self.tokens and self.updated.",
]


# --------------------------------------------------------------------------
# construction / validation
# --------------------------------------------------------------------------


def test_construct_sets_attributes_as_floats():
    b = rate_limiter.TokenBucket(10, 2)
    assert isinstance(b.capacity, float)
    assert isinstance(b.rate, float)
    assert isinstance(b.tokens, float)
    assert isinstance(b.updated, float)
    assert b.capacity == 10.0
    assert b.rate == 2.0


def test_bucket_starts_full():
    b = rate_limiter.TokenBucket(7, 1)
    assert b.tokens == 7.0


def test_default_now_is_zero():
    b = rate_limiter.TokenBucket(3, 1)
    assert b.updated == 0.0


def test_explicit_now_is_used_as_start_time():
    b = rate_limiter.TokenBucket(3, 1, now=100.5)
    assert b.updated == 100.5
    assert b.tokens == 3.0


def test_zero_capacity_rejected():
    with pytest.raises(ValueError):
        rate_limiter.TokenBucket(0, 1)


def test_negative_capacity_rejected():
    with pytest.raises(ValueError):
        rate_limiter.TokenBucket(-5, 1)


def test_zero_rate_rejected():
    with pytest.raises(ValueError):
        rate_limiter.TokenBucket(5, 0)


def test_negative_rate_rejected():
    with pytest.raises(ValueError):
        rate_limiter.TokenBucket(5, -1)


def test_capacity_error_message():
    with pytest.raises(ValueError, match="capacity must be positive"):
        rate_limiter.TokenBucket(0, 1)


def test_rate_error_message():
    with pytest.raises(ValueError, match="rate must be positive"):
        rate_limiter.TokenBucket(1, 0)


def test_fractional_capacity_and_rate_allowed():
    b = rate_limiter.TokenBucket(0.5, 0.25)
    assert b.capacity == 0.5
    assert b.rate == 0.25
    assert b.tokens == 0.5


# --------------------------------------------------------------------------
# allow: basic consumption
# --------------------------------------------------------------------------


def test_allow_returns_true_and_deducts():
    b = rate_limiter.TokenBucket(5, 1)
    assert b.allow(0.0) is True
    assert b.tokens == pytest.approx(4.0)


def test_allow_default_cost_is_one():
    b = rate_limiter.TokenBucket(5, 1)
    b.allow(0.0)
    assert b.tokens == pytest.approx(4.0)


def test_allow_burst_up_to_capacity():
    b = rate_limiter.TokenBucket(5, 1)
    results = [b.allow(0.0) for _ in range(5)]
    assert results == [True] * 5
    assert b.tokens == pytest.approx(0.0)


def test_allow_denied_when_empty():
    b = rate_limiter.TokenBucket(2, 1)
    assert b.allow(0.0) is True
    assert b.allow(0.0) is True
    assert b.allow(0.0) is False


def test_denied_request_deducts_nothing():
    b = rate_limiter.TokenBucket(1, 1)
    assert b.allow(0.0, 1.0) is True
    before = b.tokens
    assert b.allow(0.0, 1.0) is False
    assert b.tokens == before


def test_allow_with_exact_remaining_tokens_succeeds():
    b = rate_limiter.TokenBucket(3, 1)
    assert b.allow(0.0, 3.0) is True
    assert b.tokens == pytest.approx(0.0)


def test_allow_cost_equal_to_capacity_allowed():
    b = rate_limiter.TokenBucket(4, 1)
    assert b.allow(0.0, 4.0) is True


def test_allow_fractional_cost():
    b = rate_limiter.TokenBucket(1, 1)
    assert b.allow(0.0, 0.25) is True
    assert b.tokens == pytest.approx(0.75)
    assert b.allow(0.0, 0.75) is True
    assert b.tokens == pytest.approx(0.0)
    assert b.allow(0.0, 0.25) is False


def test_allow_zero_cost_always_succeeds():
    b = rate_limiter.TokenBucket(1, 1)
    assert b.allow(0.0, 1.0) is True
    assert b.tokens == pytest.approx(0.0)
    assert b.allow(0.0, 0.0) is True
    assert b.tokens == pytest.approx(0.0)


def test_allow_cost_exceeding_capacity_raises():
    b = rate_limiter.TokenBucket(2, 1)
    with pytest.raises(ValueError, match="cost exceeds capacity"):
        b.allow(0.0, 2.5)


def test_allow_cost_exceeding_capacity_does_not_touch_state():
    b = rate_limiter.TokenBucket(2, 1, now=0.0)
    with pytest.raises(ValueError):
        b.allow(50.0, 3.0)
    assert b.tokens == 2.0
    assert b.updated == 0.0


# --------------------------------------------------------------------------
# refill behaviour
# --------------------------------------------------------------------------


def test_tokens_refill_with_elapsed_time():
    b = rate_limiter.TokenBucket(10, 2)
    b.allow(0.0, 10.0)
    assert b.tokens == pytest.approx(0.0)
    assert b.allow(1.0, 2.0) is True
    assert b.tokens == pytest.approx(0.0)


def test_partial_refill_not_enough():
    b = rate_limiter.TokenBucket(10, 1)
    b.allow(0.0, 10.0)
    assert b.allow(0.5, 1.0) is False
    assert b.tokens == pytest.approx(0.5)


def test_refill_capped_at_capacity():
    b = rate_limiter.TokenBucket(5, 100)
    b.allow(0.0, 5.0)
    assert b.allow(1000.0, 5.0) is True
    assert b.tokens == pytest.approx(0.0)


def test_idle_bucket_never_exceeds_capacity():
    b = rate_limiter.TokenBucket(3, 1)
    assert b.allow(1000.0, 3.0) is True
    assert b.tokens == pytest.approx(0.0)
    assert b.allow(1000.0, 0.5) is False


def test_updated_advances_on_allow():
    b = rate_limiter.TokenBucket(5, 1)
    b.allow(3.0)
    assert b.updated == 3.0


def test_updated_advances_even_when_denied():
    b = rate_limiter.TokenBucket(1, 1)
    b.allow(0.0, 1.0)
    assert b.allow(0.25, 1.0) is False
    assert b.updated == 0.25


def test_steady_rate_sequence():
    b = rate_limiter.TokenBucket(1, 1)
    assert b.allow(0.0) is True
    assert b.allow(0.5) is False
    assert b.allow(1.0) is True
    assert b.allow(1.5) is False
    assert b.allow(2.0) is True


def test_refill_rate_scales_with_rate_parameter():
    b = rate_limiter.TokenBucket(10, 4)
    b.allow(0.0, 10.0)
    assert b.allow(0.5, 2.0) is True
    assert b.tokens == pytest.approx(0.0)


# --------------------------------------------------------------------------
# backwards / non-advancing time
# --------------------------------------------------------------------------


def test_backwards_time_refills_nothing():
    b = rate_limiter.TokenBucket(2, 1, now=10.0)
    b.allow(10.0, 2.0)
    assert b.allow(5.0, 1.0) is False
    assert b.tokens == pytest.approx(0.0)


def test_backwards_time_does_not_move_updated():
    b = rate_limiter.TokenBucket(2, 1, now=10.0)
    b.allow(10.0, 1.0)
    b.allow(3.0, 1.0)
    assert b.updated == 10.0


def test_same_timestamp_refills_nothing():
    b = rate_limiter.TokenBucket(2, 1)
    b.allow(0.0, 2.0)
    assert b.allow(0.0, 1.0) is False
    assert b.tokens == pytest.approx(0.0)


def test_time_travel_then_forward_uses_last_update():
    b = rate_limiter.TokenBucket(5, 1, now=0.0)
    b.allow(10.0, 5.0)          # updated == 10.0, tokens == 0
    assert b.allow(2.0, 1.0) is False   # backwards, no refill
    assert b.updated == 10.0
    assert b.allow(12.0, 2.0) is True   # 2 seconds since 10.0
    assert b.tokens == pytest.approx(0.0)


# --------------------------------------------------------------------------
# wait_time (return values only)
# --------------------------------------------------------------------------


def test_wait_time_zero_when_full():
    b = rate_limiter.TokenBucket(5, 1)
    assert b.wait_time(0.0, 1.0) == 0.0


def test_wait_time_zero_for_exact_capacity_cost():
    b = rate_limiter.TokenBucket(5, 2)
    assert b.wait_time(0.0, 5.0) == 0.0


def test_wait_time_when_empty():
    b = rate_limiter.TokenBucket(4, 2)
    b.allow(0.0, 4.0)
    assert b.wait_time(0.0, 1.0) == pytest.approx(0.5)


def test_wait_time_accounts_for_elapsed_time():
    b = rate_limiter.TokenBucket(10, 1)
    b.allow(0.0, 10.0)
    # 2 seconds later there are 2 tokens; need 5 -> 3 more seconds.
    assert b.wait_time(2.0, 5.0) == pytest.approx(3.0)


def test_wait_time_becomes_zero_once_refilled():
    b = rate_limiter.TokenBucket(3, 1)
    b.allow(0.0, 3.0)
    assert b.wait_time(5.0, 3.0) == 0.0


def test_wait_time_default_cost_is_one():
    b = rate_limiter.TokenBucket(2, 4)
    b.allow(0.0, 2.0)
    assert b.wait_time(0.0) == pytest.approx(0.25)


def test_wait_time_cost_exceeding_capacity_raises():
    b = rate_limiter.TokenBucket(2, 1)
    with pytest.raises(ValueError, match="cost exceeds capacity"):
        b.wait_time(0.0, 2.0001)


def test_wait_time_backwards_clock_uses_stale_state():
    b = rate_limiter.TokenBucket(2, 1, now=10.0)
    b.allow(10.0, 2.0)
    assert b.wait_time(5.0, 1.0) == pytest.approx(1.0)


def test_wait_time_never_negative():
    b = rate_limiter.TokenBucket(6, 3)
    b.allow(0.0, 6.0)
    for t in (0.0, 0.5, 1.0, 2.0, 100.0):
        assert b.wait_time(t, 2.0) >= 0.0


# --------------------------------------------------------------------------
# integration-ish scenarios
# --------------------------------------------------------------------------


def test_sustained_load_matches_rate():
    b = rate_limiter.TokenBucket(1, 1, now=0.0)
    granted = 0
    # one request every 0.5s for 10 seconds after the initial token
    for i in range(21):
        if b.allow(i * 0.5):
            granted += 1
    # initial token plus one per second for 10 seconds
    assert granted == 11


def test_burst_then_recovery():
    b = rate_limiter.TokenBucket(5, 1, now=0.0)
    assert [b.allow(0.0) for _ in range(6)] == [True] * 5 + [False]
    assert b.allow(2.0) is True
    assert b.allow(2.0) is True
    assert b.allow(2.0) is False


def test_independent_buckets_do_not_share_state():
    a = rate_limiter.TokenBucket(2, 1)
    b = rate_limiter.TokenBucket(2, 1)
    assert a.allow(0.0, 2.0) is True
    assert b.tokens == 2.0
    assert b.allow(0.0, 2.0) is True


def test_mixed_costs_sequence():
    b = rate_limiter.TokenBucket(10, 5, now=0.0)
    assert b.allow(0.0, 7.0) is True
    assert b.tokens == pytest.approx(3.0)
    assert b.allow(0.0, 4.0) is False
    assert b.allow(0.4, 4.0) is True   # +2 tokens -> 5 available
    assert b.tokens == pytest.approx(1.0)