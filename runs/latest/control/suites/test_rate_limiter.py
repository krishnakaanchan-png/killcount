import pytest

import rate_limiter
from rate_limiter import TokenBucket

SPEC_VIOLATIONS = [
    "TokenBucket: the class docstring promises that `allow` is the only method "
    "that advances time, but `wait_time` also calls `_refill`, mutating "
    "`self.tokens` and `self.updated`.",
]


# ---------------------------------------------------------------- construction

def test_starts_full_with_given_capacity():
    b = TokenBucket(5, 2)
    assert b.tokens == 5.0
    assert b.capacity == 5.0
    assert b.rate == 2.0


def test_default_now_is_zero():
    b = TokenBucket(5, 2)
    assert b.updated == 0.0


def test_now_is_stored():
    b = TokenBucket(5, 2, now=17.5)
    assert b.updated == 17.5


def test_fields_are_floats():
    b = TokenBucket(5, 2, now=3)
    assert isinstance(b.capacity, float)
    assert isinstance(b.rate, float)
    assert isinstance(b.tokens, float)
    assert isinstance(b.updated, float)


def test_zero_capacity_rejected():
    with pytest.raises(ValueError):
        TokenBucket(0, 1)


def test_negative_capacity_rejected():
    with pytest.raises(ValueError):
        TokenBucket(-1, 1)


def test_zero_rate_rejected():
    with pytest.raises(ValueError):
        TokenBucket(1, 0)


def test_negative_rate_rejected():
    with pytest.raises(ValueError):
        TokenBucket(1, -0.5)


def test_tiny_positive_values_accepted():
    b = TokenBucket(0.5, 0.25)
    assert b.capacity == 0.5
    assert b.rate == 0.25
    assert b.tokens == 0.5


# ------------------------------------------------------------------- allow

def test_allow_default_cost_is_one():
    b = TokenBucket(3, 1)
    assert b.allow(0.0) is True
    assert b.tokens == 2.0


def test_allow_deducts_explicit_cost():
    b = TokenBucket(10, 1)
    assert b.allow(0.0, 4.0) is True
    assert b.tokens == 6.0


def test_allow_returns_true_until_empty_then_false():
    b = TokenBucket(3, 1)
    assert [b.allow(0.0) for _ in range(4)] == [True, True, True, False]
    assert b.tokens == 0.0


def test_allow_failure_deducts_nothing():
    b = TokenBucket(10, 1)
    assert b.allow(0.0, 10.0) is True
    assert b.allow(0.0, 1.0) is False
    assert b.tokens == 0.0


def test_allow_partial_balance_not_consumed_on_failure():
    b = TokenBucket(10, 1.0)
    assert b.allow(0.0, 10.0) is True
    # one token refilled by t=1, still short of the requested 5
    assert b.allow(1.0, 5.0) is False
    assert b.tokens == 1.0
    assert b.allow(1.0, 1.0) is True
    assert b.tokens == 0.0


def test_allow_exactly_the_available_tokens_succeeds():
    b = TokenBucket(2, 1)
    assert b.allow(0.0, 2.0) is True
    assert b.tokens == 0.0


def test_allow_cost_equal_to_capacity_is_permitted():
    b = TokenBucket(4, 1)
    assert b.allow(0.0, 4.0) is True


def test_allow_cost_above_capacity_raises():
    b = TokenBucket(4, 1)
    with pytest.raises(ValueError):
        b.allow(0.0, 4.5)


def test_allow_cost_above_capacity_raises_before_touching_state():
    b = TokenBucket(4, 1)
    with pytest.raises(ValueError):
        b.allow(9.0, 100.0)
    assert b.tokens == 4.0
    assert b.updated == 0.0


def test_allow_zero_cost_always_succeeds():
    b = TokenBucket(1, 1)
    assert b.allow(0.0, 1.0) is True
    assert b.allow(0.0, 0.0) is True
    assert b.tokens == 0.0


# ------------------------------------------------------------------- refill

def test_refill_is_proportional_to_rate_and_elapsed():
    b = TokenBucket(10, 2.0)
    assert b.allow(0.0, 10.0) is True
    assert b.allow(1.5, 3.0) is True
    assert b.tokens == 0.0
    assert b.updated == 1.5


def test_refill_advances_updated_timestamp():
    b = TokenBucket(10, 1.0)
    b.allow(4.0, 1.0)
    assert b.updated == 4.0


def test_refill_caps_at_capacity():
    b = TokenBucket(5, 1.0)
    assert b.allow(0.0, 5.0) is True
    assert b.allow(1000.0, 5.0) is True
    assert b.tokens == 0.0
    assert b.allow(1000.0, 1.0) is False


def test_refill_never_exceeds_capacity_while_idle():
    b = TokenBucket(5, 1.0)
    b.allow(0.0, 1.0)
    b.allow(100.0, 0.0)
    assert b.tokens == 5.0


def test_exact_boundary_refill_allows_request():
    b = TokenBucket(1, 1.0)
    assert b.allow(0.0, 1.0) is True
    # exactly one token is back at t=1.0
    assert b.allow(1.0, 1.0) is True
    assert b.tokens == 0.0


def test_just_short_of_boundary_is_denied():
    b = TokenBucket(1, 1.0)
    assert b.allow(0.0, 1.0) is True
    assert b.allow(0.5, 1.0) is False


def test_time_going_backwards_refills_nothing():
    b = TokenBucket(10, 1.0)
    assert b.allow(10.0, 10.0) is True
    assert b.allow(5.0, 1.0) is False
    assert b.tokens == 0.0
    assert b.updated == 10.0


def test_after_backwards_call_forward_progress_uses_last_update():
    b = TokenBucket(10, 1.0)
    assert b.allow(10.0, 10.0) is True
    assert b.allow(2.0, 1.0) is False
    assert b.allow(12.0, 2.0) is True
    assert b.tokens == 0.0


def test_same_timestamp_refills_nothing():
    b = TokenBucket(2, 1.0)
    assert b.allow(3.0, 2.0) is True
    assert b.allow(3.0, 1.0) is False
    assert b.tokens == 0.0
    assert b.updated == 3.0


# ----------------------------------------------------------------- wait_time

def test_wait_time_zero_when_full():
    b = TokenBucket(5, 1.0)
    assert b.wait_time(0.0, 5.0) == 0.0


def test_wait_time_zero_returns_float():
    b = TokenBucket(5, 1.0)
    w = b.wait_time(0.0)
    assert isinstance(w, float)
    assert w == 0.0


def test_wait_time_when_empty_uses_rate():
    b = TokenBucket(10, 4.0)
    assert b.allow(0.0, 10.0) is True
    assert b.wait_time(0.0, 2.0) == 0.5


def test_wait_time_default_cost_is_one():
    b = TokenBucket(10, 2.0)
    assert b.allow(0.0, 10.0) is True
    assert b.wait_time(0.0) == 0.5


def test_wait_time_accounts_for_partial_balance():
    b = TokenBucket(10, 1.0)
    assert b.allow(0.0, 10.0) is True
    # at t=2 there are 2 tokens; 5 are wanted, so 3 more seconds
    assert b.wait_time(2.0, 5.0) == 3.0


def test_wait_time_shrinks_as_time_passes():
    b = TokenBucket(10, 1.0)
    assert b.allow(0.0, 10.0) is True
    assert b.wait_time(0.0, 4.0) == 4.0
    b2 = TokenBucket(10, 1.0)
    assert b2.allow(0.0, 10.0) is True
    assert b2.wait_time(3.0, 4.0) == 1.0


def test_wait_time_does_not_go_backwards_in_time():
    b = TokenBucket(10, 1.0)
    assert b.allow(10.0, 10.0) is True
    assert b.wait_time(4.0, 1.0) == 1.0


def test_wait_time_cost_equal_to_capacity_allowed():
    b = TokenBucket(4, 2.0)
    assert b.wait_time(0.0, 4.0) == 0.0


def test_wait_time_cost_above_capacity_raises():
    b = TokenBucket(4, 2.0)
    with pytest.raises(ValueError):
        b.wait_time(0.0, 4.001)


def test_wait_time_cost_above_capacity_raises_before_state_change():
    b = TokenBucket(4, 2.0)
    with pytest.raises(ValueError):
        b.wait_time(50.0, 5.0)
    assert b.updated == 0.0
    assert b.tokens == 4.0


def test_wait_time_then_allow_after_waiting():
    b = TokenBucket(5, 2.0)
    assert b.allow(0.0, 5.0) is True
    w = b.wait_time(0.0, 3.0)
    assert w == 1.5
    assert b.allow(w, 3.0) is True


def test_wait_time_zero_cost_is_zero_even_when_empty():
    b = TokenBucket(5, 2.0)
    assert b.allow(0.0, 5.0) is True
    assert b.wait_time(0.0, 0.0) == 0.0


# ------------------------------------------------------------- module surface

def test_module_exposes_token_bucket():
    assert isinstance(rate_limiter.TokenBucket, type)


def test_independent_buckets_do_not_share_state():
    a = TokenBucket(1, 1.0)
    b = TokenBucket(1, 1.0)
    assert a.allow(0.0) is True
    assert b.tokens == 1.0
    assert b.allow(0.0) is True