import inspect

import pytest

import retry_policy


# --- backoff_delay ---------------------------------------------------------

def test_backoff_first_attempt_is_base():
    assert retry_policy.backoff_delay(1) == 0.5
    assert retry_policy.backoff_delay(1, base=3.0) == 3.0


def test_backoff_exponential_growth_defaults():
    assert retry_policy.backoff_delay(2) == 1.0
    assert retry_policy.backoff_delay(3) == 2.0
    assert retry_policy.backoff_delay(4) == 4.0


def test_backoff_custom_base_and_factor():
    assert retry_policy.backoff_delay(1, base=2.0, factor=3.0, cap=1000.0) == 2.0
    assert retry_policy.backoff_delay(2, base=2.0, factor=3.0, cap=1000.0) == 6.0
    assert retry_policy.backoff_delay(3, base=2.0, factor=3.0, cap=1000.0) == 18.0


def test_backoff_clamped_to_cap():
    assert retry_policy.backoff_delay(10) == 30.0
    assert retry_policy.backoff_delay(100) == 30.0
    assert retry_policy.backoff_delay(5, base=1.0, factor=2.0, cap=10.0) == 10.0


def test_backoff_just_below_cap_is_not_clamped():
    # 1.0 * 2 ** 3 == 8.0 < cap
    assert retry_policy.backoff_delay(4, base=1.0, factor=2.0, cap=10.0) == 8.0


def test_backoff_exactly_at_cap():
    assert retry_policy.backoff_delay(4, base=1.0, factor=2.0, cap=8.0) == 8.0


def test_backoff_rejects_attempt_below_one():
    with pytest.raises(ValueError, match="attempt must be >= 1"):
        retry_policy.backoff_delay(0)
    with pytest.raises(ValueError) as excinfo:
        retry_policy.backoff_delay(-1)
    assert str(excinfo.value) == "attempt must be >= 1"


def test_backoff_attempt_one_does_not_raise():
    assert retry_policy.backoff_delay(1, base=1.0) == 1.0


def test_backoff_factor_one_is_flat():
    assert retry_policy.backoff_delay(5, base=2.0, factor=1.0, cap=100.0) == 2.0


def test_backoff_signature_defaults():
    params = inspect.signature(retry_policy.backoff_delay).parameters
    assert params["base"].default == 0.5
    assert params["factor"].default == 2.0
    assert params["cap"].default == 30.0


# --- should_retry ----------------------------------------------------------

def test_should_retry_attempt_limit_boundary():
    assert retry_policy.should_retry(500, 4, max_attempts=5) is True
    assert retry_policy.should_retry(500, 5, max_attempts=5) is False
    assert retry_policy.should_retry(500, 6, max_attempts=5) is False


def test_should_retry_default_max_attempts_is_five():
    assert retry_policy.should_retry(500, 4) is True
    assert retry_policy.should_retry(500, 5) is False
    params = inspect.signature(retry_policy.should_retry).parameters
    assert params["max_attempts"].default == 5


def test_should_retry_attempt_limit_wins_over_retryable_status():
    assert retry_policy.should_retry(429, 3, max_attempts=3) is False
    assert retry_policy.should_retry(408, 1, max_attempts=1) is False


def test_should_retry_explicit_retryable_statuses():
    assert retry_policy.should_retry(408, 1) is True
    assert retry_policy.should_retry(429, 1) is True


def test_should_retry_near_explicit_statuses_not_retryable():
    assert retry_policy.should_retry(407, 1) is False
    assert retry_policy.should_retry(409, 1) is False
    assert retry_policy.should_retry(428, 1) is False
    assert retry_policy.should_retry(430, 1) is False


def test_should_retry_501_is_permanent():
    assert retry_policy.should_retry(501, 1) is False


def test_should_retry_5xx_boundaries():
    assert retry_policy.should_retry(500, 1) is True
    assert retry_policy.should_retry(502, 1) is True
    assert retry_policy.should_retry(503, 1) is True
    assert retry_policy.should_retry(599, 1) is True
    assert retry_policy.should_retry(499, 1) is False
    assert retry_policy.should_retry(600, 1) is False
    assert retry_policy.should_retry(601, 1) is False


def test_should_retry_common_permanent_statuses():
    for status in (200, 201, 301, 400, 401, 403, 404):
        assert retry_policy.should_retry(status, 1) is False


# --- parse_retry_after -----------------------------------------------------

def test_parse_retry_after_none():
    assert retry_policy.parse_retry_after(None) is None


def test_parse_retry_after_empty_and_whitespace():
    assert retry_policy.parse_retry_after("") is None
    assert retry_policy.parse_retry_after("   ") is None


def test_parse_retry_after_integer_string():
    result = retry_policy.parse_retry_after("120")
    assert result == 120.0
    assert isinstance(result, float)


def test_parse_retry_after_strips_whitespace():
    assert retry_policy.parse_retry_after("  42  ") == 42.0


def test_parse_retry_after_accepts_int_value():
    assert retry_policy.parse_retry_after(30) == 30.0


def test_parse_retry_after_zero():
    assert retry_policy.parse_retry_after("0") == 0.0


def test_parse_retry_after_negative_clamped_to_zero():
    assert retry_policy.parse_retry_after("-5") == 0.0
    assert retry_policy.parse_retry_after(-1) == 0.0


def test_parse_retry_after_non_integer_returns_none():
    assert retry_policy.parse_retry_after("abc") is None
    assert retry_policy.parse_retry_after("1.5") is None
    assert retry_policy.parse_retry_after("12s") is None
    assert retry_policy.parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") is None


def test_parse_retry_after_now_does_not_affect_result():
    assert retry_policy.parse_retry_after("10", now=0.0) == 10.0
    assert retry_policy.parse_retry_after("10", now=999.0) == 10.0
    assert retry_policy.parse_retry_after("-10", now=999.0) == 0.0


def test_parse_retry_after_now_default_is_zero():
    params = inspect.signature(retry_policy.parse_retry_after).parameters
    assert params["now"].default == 0.0