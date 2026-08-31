import pytest

import rate_limiter
from rate_limiter import TokenBucket

SPEC_VIOLATIONS = [
    "TokenBucket.wait_time: the class docstring promises `allow` is the only "
    "method that advances time, but wait_time calls _refill and therefore "
    "mutates self.tokens and self.updated.",
]


def test_init_rejects_nonpositive_capacity():
    with pytest.raises(ValueError, match="capacity must be positive"):
        TokenBucket(0, 1.0)
    with pytest.raises(ValueError, match="capacity must be positive"):
        TokenBucket(-1, 1.0)


def test_init_rejects_nonpositive_rate():
    with pytest.raises(ValueError, match="rate must be positive"):
        TokenBucket(1, 0)
    with pytest.raises(ValueError, match="rate must be positive"):
        TokenBucket(1, -2.5)


def test_init_accepts_smallest_positive_values():
    b = TokenBucket(0.5, 0.25)
    assert b.capacity == 0.5
    assert b.rate == 0.25


def test_starts_full_and_coerces_to_float():
    b = TokenBucket(3, 2, now=100)
    assert b.capacity == 3.0
    assert b.rate == 2.0
    assert b.tokens == 3.0
    assert b.updated == 100.0
    assert isinstance(b.capacity, float)
    assert isinstance(b.rate, float)
    assert isinstance(b.tokens, float)
    assert isinstance(b.updated, float)


def test_allow_default_cost_is_one():
    b = TokenBucket(3, 1.0)
    assert b.allow(0.0) is True
    assert b.allow(0.0) is True
    assert b.allow(0.0) is True
    assert b.allow(0.0) is False
    assert b.tokens == 0.0


def test_allow_deducts_exactly_the_cost():
    b = TokenBucket(10, 1.0)
    assert b.allow(0.0, 2.5) is True
    assert b.tokens == 7.5
    assert b.allow(0.0, 7.5) is True
    assert b.tokens == 0.0


def test_allow_succeeds_when_tokens_exactly_equal_cost():
    b = TokenBucket(10, 1.0)
    assert b.allow(0.0, 10.0) is True
    assert b.tokens == 0.0


def test_allow_cost_equal_to_capacity_is_permitted():
    b = TokenBucket(4, 1.0)
    assert b.allow(0.0, 4.0) is True


def test_allow_cost_above_capacity_raises():
    b = TokenBucket(4, 1.0)
    with pytest.raises(ValueError, match="cost exceeds capacity"):
        b.allow(0.0, 4.000001)
    # nothing was consumed by the failed call
    assert b.tokens == 4.0


def test_allow_denied_deducts_nothing():
    b = TokenBucket(2, 1.0)
    assert b.allow(0.0, 2.0) is True
    assert b.tokens == 0.0
    assert b.allow(1.0, 2.0) is False
    # the one token refilled at t=1 is still there
    assert b.tokens == 1.0
    assert b.allow(1.0, 1.0) is True
    assert b.allow(1.0, 1.0) is False


def test_refill_is_elapsed_times_rate():
    b = TokenBucket(10, 4.0)
    assert b.allow(0.0, 10.0) is True
    assert b.tokens == 0.0
    assert b.allow(1.0, 4.0) is True
    assert b.tokens == 0.0
    assert b.allow(1.0, 0.5) is False


def test_partial_refill_adds_to_existing_tokens():
    b = TokenBucket(10, 1.0)
    assert b.allow(0.0, 6.0) is True
    assert b.tokens == 4.0
    assert b.allow(2.0, 6.0) is True
    assert b.tokens == 0.0
    assert b.allow(2.0, 0.5) is False


def test_refill_is_capped_at_capacity():
    b = TokenBucket(10, 2.0)
    assert b.allow(0.0, 10.0) is True
    assert b.allow(100.0, 10.0) is True
    assert b.tokens == 0.0
    assert b.allow(100.0, 0.5) is False


def test_updated_advances_on_every_refill():
    b = TokenBucket(10, 1.0)
    assert b.allow(0.0, 10.0) is True
    assert b.allow(1.0, 1.0) is True
    assert b.updated == 1.0
    assert b.allow(2.0, 1.0) is True
    assert b.updated == 2.0
    assert b.tokens == 0.0
    assert b.allow(2.0, 0.5) is False


def test_time_never_moves_backwards():
    b = TokenBucket(10, 1.0)
    assert b.allow(5.0, 10.0) is True
    assert b.tokens == 0.0
    assert b.updated == 5.0
    # earlier timestamp: no refill, no state change
    assert b.allow(1.0, 1.0) is False
    assert b.tokens == 0.0
    assert b.updated == 5.0
    # and later time is still measured from t=5
    assert b.allow(6.0, 1.0) is True
    assert b.tokens == 0.0


def test_backwards_time_does_not_drain_tokens():
    b = TokenBucket(10, 1.0)
    assert b.allow(10.0, 1.0) is True
    assert b.tokens == 9.0
    assert b.allow(0.0, 9.0) is True
    assert b.tokens == 0.0


def test_equal_timestamp_refills_nothing():
    b = TokenBucket(5, 1.0)
    assert b.allow(3.0, 5.0) is True
    assert b.allow(3.0, 0.5) is False
    assert b.tokens == 0.0


def test_wait_time_zero_when_tokens_available():
    b = TokenBucket(5, 2.0)
    result = b.wait_time(0.0, 5.0)
    assert result == 0.0
    assert isinstance(result, float)


def test_wait_time_zero_at_exact_boundary():
    b = TokenBucket(5, 2.0)
    assert b.allow(0.0, 4.0) is True
    assert b.wait_time(0.0, 1.0) == 0.0


def test_wait_time_after_full_drain():
    b = TokenBucket(10, 2.0)
    assert b.allow(0.0, 10.0) is True
    assert b.wait_time(0.0, 10.0) == 5.0
    assert b.wait_time(0.0, 1.0) == 0.5


def test_wait_time_accounts_for_refill_since_last_update():
    b = TokenBucket(10, 4.0)
    assert b.allow(0.0, 10.0) is True
    # at t=1 the bucket holds 4 tokens, 6 more are needed at 4 tokens/sec
    assert b.wait_time(1.0, 10.0) == 1.5


def test_wait_time_default_cost_is_one():
    b = TokenBucket(3, 0.5)
    assert b.allow(0.0, 3.0) is True
    assert b.wait_time(0.0) == 2.0


def test_wait_time_cost_above_capacity_raises():
    b = TokenBucket(3, 1.0)
    with pytest.raises(ValueError, match="cost exceeds capacity"):
        b.wait_time(0.0, 3.5)


def test_wait_time_cost_equal_to_capacity_is_permitted():
    b = TokenBucket(3, 1.0)
    assert b.wait_time(0.0, 3.0) == 0.0


def test_wait_time_ignores_backwards_time():
    b = TokenBucket(4, 1.0)
    assert b.allow(10.0, 4.0) is True
    assert b.wait_time(5.0, 2.0) == 2.0


def test_module_has_docstring():
    assert rate_limiter.__doc__
    assert TokenBucket.allow.__doc__