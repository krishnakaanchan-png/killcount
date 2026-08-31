import pytest

import rate_limiter
from rate_limiter import TokenBucket

SPEC_VIOLATIONS = [
    "wait_time: the class docstring promises `allow` is the only method that "
    "advances time, but wait_time calls _refill and therefore mutates "
    "self.tokens and self.updated as a side effect.",
]


def test_init_stores_floats():
    b = TokenBucket(3, 2, now=7)
    assert b.capacity == 3.0
    assert isinstance(b.capacity, float)
    assert b.rate == 2.0
    assert isinstance(b.rate, float)
    assert b.tokens == 3.0
    assert isinstance(b.tokens, float)
    assert b.updated == 7.0
    assert isinstance(b.updated, float)


def test_init_default_now_is_zero():
    b = TokenBucket(2, 5)
    assert b.updated == 0.0


def test_init_rejects_zero_capacity():
    with pytest.raises(ValueError) as exc:
        TokenBucket(0, 1)
    assert str(exc.value) == "capacity must be positive"


def test_init_rejects_negative_capacity():
    with pytest.raises(ValueError) as exc:
        TokenBucket(-1, 1)
    assert str(exc.value) == "capacity must be positive"


def test_init_accepts_tiny_positive_capacity():
    b = TokenBucket(0.5, 1)
    assert b.capacity == 0.5


def test_init_rejects_zero_rate():
    with pytest.raises(ValueError) as exc:
        TokenBucket(1, 0)
    assert str(exc.value) == "rate must be positive"


def test_init_rejects_negative_rate():
    with pytest.raises(ValueError) as exc:
        TokenBucket(1, -2)
    assert str(exc.value) == "rate must be positive"


def test_init_accepts_tiny_positive_rate():
    b = TokenBucket(1, 0.25)
    assert b.rate == 0.25


def test_capacity_checked_before_rate():
    with pytest.raises(ValueError) as exc:
        TokenBucket(0, 0)
    assert str(exc.value) == "capacity must be positive"


def test_bucket_starts_full():
    b = TokenBucket(3, 1, now=0.0)
    assert b.allow(0.0, 3.0) is True
    assert b.tokens == 0.0


def test_allow_default_cost_is_one():
    b = TokenBucket(1, 1, now=0.0)
    assert b.allow(0.0) is True
    assert b.tokens == 0.0
    assert b.allow(0.0) is False


def test_allow_deducts_cost():
    b = TokenBucket(10, 1, now=0.0)
    assert b.allow(0.0, 4.0) is True
    assert b.tokens == 6.0
    assert b.allow(0.0, 2.5) is True
    assert b.tokens == 3.5


def test_allow_exact_boundary_succeeds():
    b = TokenBucket(10, 2, now=0.0)
    assert b.allow(0.0, 9.0) is True
    assert b.tokens == 1.0
    assert b.allow(0.0, 1.0) is True
    assert b.tokens == 0.0


def test_allow_failure_deducts_nothing():
    b = TokenBucket(2, 1, now=0.0)
    assert b.allow(0.0, 2.0) is True
    assert b.allow(0.0, 0.5) is False
    assert b.tokens == 0.0
    assert b.allow(0.0, 0.0) is True
    assert b.tokens == 0.0


def test_allow_cost_equal_to_capacity_is_allowed():
    b = TokenBucket(4, 1, now=0.0)
    assert b.allow(0.0, 4.0) is True


def test_allow_cost_above_capacity_raises():
    b = TokenBucket(4, 1, now=0.0)
    with pytest.raises(ValueError) as exc:
        b.allow(0.0, 4.5)
    assert str(exc.value) == "cost exceeds capacity"


def test_allow_raises_before_touching_state():
    b = TokenBucket(2, 1, now=0.0)
    assert b.allow(0.0, 2.0) is True
    assert b.tokens == 0.0
    with pytest.raises(ValueError):
        b.allow(100.0, 3.0)
    assert b.tokens == 0.0
    assert b.updated == 0.0


def test_refill_is_proportional_to_rate_and_elapsed():
    b = TokenBucket(10, 2, now=0.0)
    assert b.allow(0.0, 10.0) is True
    assert b.allow(1.0, 2.0) is True
    assert b.tokens == 0.0
    assert b.allow(1.0, 0.25) is False


def test_refill_partial_second():
    b = TokenBucket(10, 4, now=0.0)
    assert b.allow(0.0, 10.0) is True
    assert b.allow(0.5, 2.0) is True
    assert b.tokens == 0.0


def test_refill_caps_at_capacity():
    b = TokenBucket(5, 1, now=0.0)
    assert b.allow(0.0, 5.0) is True
    assert b.allow(1000.0, 5.0) is True
    assert b.tokens == 0.0
    assert b.allow(1000.0, 0.1) is False


def test_refill_from_full_does_not_exceed_capacity():
    b = TokenBucket(5, 1, now=0.0)
    assert b.allow(1000.0, 5.0) is True
    assert b.allow(1000.0, 0.5) is False


def test_refill_is_a_complete_no_op_when_no_time_elapsed():
    # Zero elapsed time short-circuits: the token count is left exactly as it
    # was, without even the capacity clamp being applied.
    b = TokenBucket(5, 1, now=2.0)
    b.tokens = 12.0
    assert b.allow(2.0, 1.0) is True
    assert b.tokens == 11.0


def test_refill_is_a_complete_no_op_when_time_moves_backwards():
    b = TokenBucket(5, 1, now=2.0)
    b.tokens = 12.0
    assert b.allow(1.0, 1.0) is True
    assert b.tokens == 11.0
    assert b.updated == 2.0


def test_refill_advances_updated_so_time_is_not_counted_twice():
    b = TokenBucket(10, 1, now=0.0)
    assert b.allow(0.0, 10.0) is True
    assert b.allow(3.0, 3.0) is True
    assert b.tokens == 0.0
    assert b.updated == 3.0
    # only one further second elapses, so 2 tokens must not be available
    assert b.allow(4.0, 2.0) is False
    assert b.allow(4.0, 1.0) is True


def test_backwards_time_refills_nothing_and_keeps_updated():
    b = TokenBucket(10, 1, now=100.0)
    assert b.allow(100.0, 10.0) is True
    assert b.allow(50.0, 1.0) is False
    assert b.tokens == 0.0
    assert b.updated == 100.0
    assert b.allow(101.0, 1.0) is True
    assert b.allow(101.0, 0.5) is False


def test_same_time_refills_nothing():
    b = TokenBucket(10, 1, now=5.0)
    assert b.allow(5.0, 10.0) is True
    assert b.allow(5.0, 0.001) is False
    assert b.updated == 5.0


def test_wait_time_zero_when_full():
    b = TokenBucket(4, 2, now=0.0)
    assert b.wait_time(0.0, 4.0) == 0.0
    assert b.wait_time(0.0, 1.0) == 0.0


def test_wait_time_zero_at_exact_boundary():
    b = TokenBucket(10, 2, now=0.0)
    assert b.allow(0.0, 9.0) is True
    assert b.wait_time(0.0, 1.0) == 0.0


def test_wait_time_when_empty():
    b = TokenBucket(10, 2, now=0.0)
    assert b.allow(0.0, 10.0) is True
    assert b.wait_time(0.0, 1.0) == 0.5
    assert b.wait_time(0.0, 10.0) == 5.0


def test_wait_time_accounts_for_partial_tokens():
    b = TokenBucket(10, 4, now=0.0)
    assert b.allow(0.0, 9.0) is True
    # 1 token left, need 3 more at 4/s -> 0.5s
    assert b.wait_time(0.0, 3.0) == 0.5


def test_wait_time_default_cost_is_one():
    b = TokenBucket(1, 0.5, now=0.0)
    assert b.allow(0.0) is True
    assert b.wait_time(0.0) == 2.0


def test_wait_time_shrinks_as_time_passes():
    b = TokenBucket(10, 1, now=0.0)
    assert b.allow(0.0, 10.0) is True
    assert b.wait_time(2.0, 5.0) == 3.0


def test_wait_time_backwards_time_refills_nothing():
    b = TokenBucket(10, 1, now=100.0)
    assert b.allow(100.0, 10.0) is True
    assert b.wait_time(90.0, 4.0) == 4.0


def test_wait_time_cost_equal_capacity_ok():
    b = TokenBucket(3, 1, now=0.0)
    assert b.wait_time(0.0, 3.0) == 0.0


def test_wait_time_cost_above_capacity_raises():
    b = TokenBucket(3, 1, now=0.0)
    with pytest.raises(ValueError) as exc:
        b.wait_time(0.0, 3.5)
    assert str(exc.value) == "cost exceeds capacity"


def test_wait_time_raises_before_touching_state():
    b = TokenBucket(2, 1, now=0.0)
    assert b.allow(0.0, 2.0) is True
    with pytest.raises(ValueError):
        b.wait_time(50.0, 5.0)
    assert b.tokens == 0.0
    assert b.updated == 0.0


def test_sequence_of_admissions_over_time():
    b = TokenBucket(2, 1, now=0.0)
    assert b.allow(0.0) is True
    assert b.allow(0.0) is True
    assert b.allow(0.0) is False
    assert b.allow(0.9) is False
    assert b.allow(1.0) is True
    assert b.allow(1.0) is False
    assert b.allow(10.0) is True
    assert b.allow(10.0) is True
    assert b.allow(10.0) is False


def test_module_docstring_present():
    assert rate_limiter.__doc__ is not None