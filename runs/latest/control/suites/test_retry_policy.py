import pytest

import retry_policy


# ---------------------------------------------------------------- backoff_delay

def test_backoff_delay_first_attempt_is_base():
    assert retry_policy.backoff_delay(1) == 0.5


def test_backoff_delay_default_progression():
    assert retry_policy.backoff_delay(2) == 1.0
    assert retry_policy.backoff_delay(3) == 2.0
    assert retry_policy.backoff_delay(4) == 4.0
    assert retry_policy.backoff_delay(5) == 8.0
    assert retry_policy.backoff_delay(6) == 16.0


def test_backoff_delay_clamped_to_cap():
    assert retry_policy.backoff_delay(7) == 30.0
    assert retry_policy.backoff_delay(100) == 30.0


def test_backoff_delay_exact_cap_boundary():
    # base=1, factor=2 -> attempt 5 gives 16, attempt 6 gives 32 (clamped)
    assert retry_policy.backoff_delay(5, base=1.0, factor=2.0, cap=16.0) == 16.0
    assert retry_policy.backoff_delay(6, base=1.0, factor=2.0, cap=16.0) == 16.0


def test_backoff_delay_custom_base_and_factor():
    assert retry_policy.backoff_delay(1, base=2.0, factor=3.0) == 2.0
    assert retry_policy.backoff_delay(2, base=2.0, factor=3.0) == 6.0
    assert retry_policy.backoff_delay(3, base=2.0, factor=3.0) == 18.0


def test_backoff_delay_factor_one_is_constant():
    assert retry_policy.backoff_delay(1, base=3.0, factor=1.0) == 3.0
    assert retry_policy.backoff_delay(9, base=3.0, factor=1.0) == 3.0


def test_backoff_delay_never_exceeds_cap():
    for attempt in range(1, 20):
        assert retry_policy.backoff_delay(attempt) <= 30.0


def test_backoff_delay_zero_attempt_raises():
    with pytest.raises(ValueError):
        retry_policy.backoff_delay(0)


def test_backoff_delay_negative_attempt_raises():
    with pytest.raises(ValueError):
        retry_policy.backoff_delay(-5)


def test_backoff_delay_attempt_one_does_not_raise():
    assert retry_policy.backoff_delay(1, base=1.0) == 1.0


def test_backoff_delay_small_cap_applies_to_first_attempt():
    assert retry_policy.backoff_delay(1, base=10.0, cap=2.0) == 2.0


# ---------------------------------------------------------------- should_retry

def test_should_retry_408_and_429_retryable():
    assert retry_policy.should_retry(408, 1) is True
    assert retry_policy.should_retry(429, 1) is True


def test_should_retry_5xx_retryable():
    assert retry_policy.should_retry(500, 1) is True
    assert retry_policy.should_retry(503, 1) is True
    assert retry_policy.should_retry(599, 1) is True


def test_should_retry_501_is_permanent():
    assert retry_policy.should_retry(501, 1) is False


def test_should_retry_non_5xx_permanent():
    for status in (200, 204, 301, 400, 401, 404, 409, 499, 600, 700):
        assert retry_policy.should_retry(status, 1) is False


def test_should_retry_attempt_boundary():
    assert retry_policy.should_retry(500, 4, max_attempts=5) is True
    assert retry_policy.should_retry(500, 5, max_attempts=5) is False
    assert retry_policy.should_retry(500, 6, max_attempts=5) is False


def test_should_retry_attempt_limit_beats_retryable_status():
    assert retry_policy.should_retry(408, 5) is False
    assert retry_policy.should_retry(429, 5) is False


def test_should_retry_default_max_attempts_is_five():
    assert retry_policy.should_retry(503, 4) is True
    assert retry_policy.should_retry(503, 5) is False


def test_should_retry_custom_max_attempts():
    assert retry_policy.should_retry(500, 1, max_attempts=2) is True
    assert retry_policy.should_retry(500, 2, max_attempts=2) is False
    assert retry_policy.should_retry(500, 9, max_attempts=10) is True


def test_should_retry_max_attempts_one_never_retries():
    assert retry_policy.should_retry(500, 1, max_attempts=1) is False


# ------------------------------------------------------------ parse_retry_after

def test_parse_retry_after_none():
    assert retry_policy.parse_retry_after(None) is None


def test_parse_retry_after_integer_string():
    assert retry_policy.parse_retry_after("120") == 120.0


def test_parse_retry_after_returns_float():
    result = retry_policy.parse_retry_after("7")
    assert isinstance(result, float)
    assert result == 7.0


def test_parse_retry_after_accepts_int_value():
    assert retry_policy.parse_retry_after(30) == 30.0


def test_parse_retry_after_strips_whitespace():
    assert retry_policy.parse_retry_after("  42  ") == 42.0
    assert retry_policy.parse_retry_after("\t9\n") == 9.0


def test_parse_retry_after_zero():
    assert retry_policy.parse_retry_after("0") == 0.0


def test_parse_retry_after_negative_clamped_to_zero():
    assert retry_policy.parse_retry_after("-1") == 0.0
    assert retry_policy.parse_retry_after("-3600") == 0.0
    assert retry_policy.parse_retry_after(-5) == 0.0


def test_parse_retry_after_empty_string():
    assert retry_policy.parse_retry_after("") is None


def test_parse_retry_after_whitespace_only():
    assert retry_policy.parse_retry_after("   ") is None


def test_parse_retry_after_non_numeric():
    assert retry_policy.parse_retry_after("abc") is None
    assert retry_policy.parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") is None


def test_parse_retry_after_fractional_not_supported():
    assert retry_policy.parse_retry_after("1.5") is None
    assert retry_policy.parse_retry_after(1.5) is None


def test_parse_retry_after_ignores_now():
    assert retry_policy.parse_retry_after("10", now=1000.0) == 10.0
    assert retry_policy.parse_retry_after("10", now=-5.0) == 10.0
    assert retry_policy.parse_retry_after("bad", now=99.0) is None
    assert retry_policy.parse_retry_after(None, now=99.0) is None