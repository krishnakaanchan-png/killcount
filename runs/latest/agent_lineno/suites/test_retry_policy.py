import pytest

import retry_policy


# ---------------- backoff_delay ----------------

def test_backoff_delay_attempt_one_is_base():
    assert retry_policy.backoff_delay(1) == 0.5


def test_backoff_delay_default_growth_sequence():
    assert retry_policy.backoff_delay(2) == 1.0
    assert retry_policy.backoff_delay(3) == 2.0
    assert retry_policy.backoff_delay(4) == 4.0
    assert retry_policy.backoff_delay(5) == 8.0
    assert retry_policy.backoff_delay(6) == 16.0


def test_backoff_delay_default_cap_is_30():
    # 0.5 * 2**6 == 32 which exceeds the default cap of 30
    assert retry_policy.backoff_delay(7) == 30.0
    assert retry_policy.backoff_delay(100) == 30.0


def test_backoff_delay_clamps_to_cap_not_below():
    assert retry_policy.backoff_delay(10, base=1.0, factor=2.0, cap=5.0) == 5.0
    # exactly at the cap
    assert retry_policy.backoff_delay(3, base=1.0, factor=2.0, cap=4.0) == 4.0
    # below the cap is returned unchanged
    assert retry_policy.backoff_delay(2, base=1.0, factor=2.0, cap=100.0) == 2.0


def test_backoff_delay_custom_base_and_factor():
    assert retry_policy.backoff_delay(1, base=3.0, factor=10.0, cap=1e9) == 3.0
    assert retry_policy.backoff_delay(2, base=3.0, factor=10.0, cap=1e9) == 30.0
    assert retry_policy.backoff_delay(3, base=3.0, factor=10.0, cap=1e9) == 300.0


def test_backoff_delay_factor_one_is_constant():
    assert retry_policy.backoff_delay(5, base=2.0, factor=1.0, cap=100.0) == 2.0


def test_backoff_delay_zero_base():
    assert retry_policy.backoff_delay(4, base=0.0, factor=2.0, cap=10.0) == 0.0


def test_backoff_delay_rejects_attempt_below_one():
    with pytest.raises(ValueError) as excinfo:
        retry_policy.backoff_delay(0)
    assert str(excinfo.value) == "attempt must be >= 1"
    with pytest.raises(ValueError) as excinfo2:
        retry_policy.backoff_delay(-1)
    assert str(excinfo2.value) == "attempt must be >= 1"


def test_backoff_delay_error_message_mentions_attempt():
    with pytest.raises(ValueError, match=r"attempt must be >= 1"):
        retry_policy.backoff_delay(-100, base=1.0)


def test_backoff_delay_attempt_one_does_not_raise():
    # boundary: 1 is valid
    assert retry_policy.backoff_delay(1, base=7.0, factor=2.0, cap=100.0) == 7.0


# ---------------- should_retry ----------------

def test_should_retry_attempt_limit_boundary_default():
    assert retry_policy.should_retry(500, 4) is True
    assert retry_policy.should_retry(500, 5) is False
    assert retry_policy.should_retry(500, 6) is False


def test_should_retry_attempt_limit_boundary_custom():
    assert retry_policy.should_retry(429, 2, max_attempts=3) is True
    assert retry_policy.should_retry(429, 3, max_attempts=3) is False
    assert retry_policy.should_retry(429, 1, max_attempts=1) is False


def test_should_retry_retryable_4xx_statuses():
    assert retry_policy.should_retry(408, 1) is True
    assert retry_policy.should_retry(429, 1) is True


def test_should_retry_501_is_permanent():
    assert retry_policy.should_retry(501, 1) is False


def test_should_retry_other_5xx_are_retryable():
    for status in (500, 502, 503, 504, 599):
        assert retry_policy.should_retry(status, 1) is True


def test_should_retry_status_range_boundaries():
    assert retry_policy.should_retry(499, 1) is False
    assert retry_policy.should_retry(500, 1) is True
    assert retry_policy.should_retry(599, 1) is True
    assert retry_policy.should_retry(600, 1) is False


def test_should_retry_non_retryable_statuses():
    for status in (200, 201, 301, 400, 401, 403, 404, 409, 410, 418, 428, 430):
        assert retry_policy.should_retry(status, 1) is False


def test_should_retry_attempt_limit_wins_over_retryable_status():
    assert retry_policy.should_retry(408, 9, max_attempts=5) is False
    assert retry_policy.should_retry(503, 9, max_attempts=5) is False


# ---------------- parse_retry_after ----------------

def test_parse_retry_after_none():
    assert retry_policy.parse_retry_after(None) is None


def test_parse_retry_after_empty_and_whitespace():
    assert retry_policy.parse_retry_after("") is None
    assert retry_policy.parse_retry_after("   ") is None
    assert retry_policy.parse_retry_after("\t\n") is None


def test_parse_retry_after_integer_string():
    assert retry_policy.parse_retry_after("120") == 120.0


def test_parse_retry_after_strips_surrounding_whitespace():
    assert retry_policy.parse_retry_after("  7  ") == 7.0


def test_parse_retry_after_returns_float():
    result = retry_policy.parse_retry_after("3")
    assert isinstance(result, float)
    assert not isinstance(result, int)


def test_parse_retry_after_accepts_int_value():
    assert retry_policy.parse_retry_after(15) == 15.0


def test_parse_retry_after_zero():
    assert retry_policy.parse_retry_after("0") == 0.0


def test_parse_retry_after_negative_clamped_to_zero():
    assert retry_policy.parse_retry_after("-1") == 0.0
    assert retry_policy.parse_retry_after("-500") == 0.0


def test_parse_retry_after_non_integer_returns_none():
    assert retry_policy.parse_retry_after("abc") is None
    assert retry_policy.parse_retry_after("1.5") is None
    assert retry_policy.parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") is None
    assert retry_policy.parse_retry_after("12 seconds") is None


def test_parse_retry_after_default_now_is_zero():
    import inspect

    sig = inspect.signature(retry_policy.parse_retry_after)
    assert sig.parameters["now"].default == 0.0


def test_parse_retry_after_ignores_now_argument():
    assert retry_policy.parse_retry_after("10", now=1000.0) == 10.0
    assert retry_policy.parse_retry_after("-10", now=1000.0) == 0.0
    assert retry_policy.parse_retry_after(None, now=1000.0) is None
    assert retry_policy.parse_retry_after("bad", now=1000.0) is None
    assert retry_policy.parse_retry_after("", now=-5.0) is None