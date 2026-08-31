"""Tests for retry_policy.py"""
import pytest

import retry_policy


SPEC_VIOLATIONS = [
    "should_retry: docstring says 'any 5xx' is retryable but in the same breath "
    "says 'everything else, including 501, is treated as permanent'; the code "
    "special-cases 501 as non-retryable, so the 501 case is self-contradictory "
    "and left untested.",
]


# ---------------------------------------------------------------------------
# backoff_delay
# ---------------------------------------------------------------------------


def test_backoff_delay_first_attempt_is_base():
    assert retry_policy.backoff_delay(1) == pytest.approx(0.5)


def test_backoff_delay_default_progression():
    expected = [0.5, 1.0, 2.0, 4.0, 8.0, 16.0]
    for attempt, want in enumerate(expected, start=1):
        assert retry_policy.backoff_delay(attempt) == pytest.approx(want)


def test_backoff_delay_clamped_to_default_cap():
    # 0.5 * 2 ** 6 == 32.0 which exceeds the 30.0 cap
    assert retry_policy.backoff_delay(7) == pytest.approx(30.0)
    assert retry_policy.backoff_delay(50) == pytest.approx(30.0)


def test_backoff_delay_exactly_at_cap_is_not_altered():
    # base 1.0, factor 2 -> attempt 5 gives exactly 16.0
    assert retry_policy.backoff_delay(5, base=1.0, factor=2.0, cap=16.0) == pytest.approx(16.0)


def test_backoff_delay_custom_base_and_factor():
    assert retry_policy.backoff_delay(1, base=2.0, factor=3.0, cap=1000.0) == pytest.approx(2.0)
    assert retry_policy.backoff_delay(2, base=2.0, factor=3.0, cap=1000.0) == pytest.approx(6.0)
    assert retry_policy.backoff_delay(3, base=2.0, factor=3.0, cap=1000.0) == pytest.approx(18.0)


def test_backoff_delay_factor_one_is_constant():
    for attempt in range(1, 6):
        assert retry_policy.backoff_delay(attempt, base=1.25, factor=1.0) == pytest.approx(1.25)


def test_backoff_delay_fractional_factor_shrinks():
    assert retry_policy.backoff_delay(3, base=8.0, factor=0.5, cap=100.0) == pytest.approx(2.0)


def test_backoff_delay_zero_base_is_zero():
    for attempt in range(1, 5):
        assert retry_policy.backoff_delay(attempt, base=0.0) == pytest.approx(0.0)


def test_backoff_delay_zero_cap_forces_zero():
    assert retry_policy.backoff_delay(3, cap=0.0) == pytest.approx(0.0)


def test_backoff_delay_is_non_decreasing_with_default_growth():
    delays = [retry_policy.backoff_delay(a) for a in range(1, 12)]
    for earlier, later in zip(delays, delays[1:]):
        assert later >= earlier


def test_backoff_delay_never_exceeds_cap():
    for attempt in range(1, 30):
        assert retry_policy.backoff_delay(attempt, base=1.0, factor=3.0, cap=7.5) <= 7.5


def test_backoff_delay_rejects_attempt_zero():
    with pytest.raises(ValueError):
        retry_policy.backoff_delay(0)


def test_backoff_delay_rejects_negative_attempt():
    with pytest.raises(ValueError):
        retry_policy.backoff_delay(-1)
    with pytest.raises(ValueError):
        retry_policy.backoff_delay(-100)


def test_backoff_delay_error_message_mentions_attempt():
    with pytest.raises(ValueError) as excinfo:
        retry_policy.backoff_delay(0)
    assert "attempt" in str(excinfo.value)


def test_backoff_delay_returns_number():
    assert isinstance(retry_policy.backoff_delay(2), float)


# ---------------------------------------------------------------------------
# should_retry
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", [408, 429])
def test_should_retry_explicit_retryable_statuses(status):
    assert retry_policy.should_retry(status, attempt=1) is True


@pytest.mark.parametrize("status", [500, 502, 503, 504, 599])
def test_should_retry_server_errors(status):
    assert retry_policy.should_retry(status, attempt=1) is True


@pytest.mark.parametrize("status", [200, 201, 204, 301, 400, 401, 403, 404, 409, 418, 499])
def test_should_retry_permanent_statuses(status):
    assert retry_policy.should_retry(status, attempt=1) is False


@pytest.mark.parametrize("status", [600, 601, 700])
def test_should_retry_above_5xx_range_is_permanent(status):
    assert retry_policy.should_retry(status, attempt=1) is False


def test_should_retry_stops_at_max_attempts_default():
    assert retry_policy.should_retry(500, attempt=4) is True
    assert retry_policy.should_retry(500, attempt=5) is False


def test_should_retry_stops_beyond_max_attempts():
    assert retry_policy.should_retry(429, attempt=6) is False
    assert retry_policy.should_retry(503, attempt=99) is False


def test_should_retry_custom_max_attempts():
    assert retry_policy.should_retry(500, attempt=2, max_attempts=3) is True
    assert retry_policy.should_retry(500, attempt=3, max_attempts=3) is False


def test_should_retry_max_attempts_one_never_retries():
    for status in (408, 429, 500, 503):
        assert retry_policy.should_retry(status, attempt=1, max_attempts=1) is False


def test_should_retry_attempt_limit_beats_retryable_status():
    # A retryable status still returns False once the budget is exhausted.
    assert retry_policy.should_retry(408, attempt=5, max_attempts=5) is False


def test_should_retry_attempt_zero_still_allowed():
    assert retry_policy.should_retry(500, attempt=0) is True
    assert retry_policy.should_retry(404, attempt=0) is False


def test_should_retry_returns_bool():
    assert isinstance(retry_policy.should_retry(500, 1), bool)
    assert isinstance(retry_policy.should_retry(404, 1), bool)


def test_should_retry_5xx_boundaries():
    assert retry_policy.should_retry(499, attempt=1) is False
    assert retry_policy.should_retry(500, attempt=1) is True
    assert retry_policy.should_retry(599, attempt=1) is True
    assert retry_policy.should_retry(600, attempt=1) is False


# ---------------------------------------------------------------------------
# parse_retry_after
# ---------------------------------------------------------------------------


def test_parse_retry_after_none_returns_none():
    assert retry_policy.parse_retry_after(None) is None


def test_parse_retry_after_empty_string_returns_none():
    assert retry_policy.parse_retry_after("") is None


def test_parse_retry_after_whitespace_only_returns_none():
    assert retry_policy.parse_retry_after("   ") is None
    assert retry_policy.parse_retry_after("\t\n") is None


def test_parse_retry_after_plain_integer_string():
    assert retry_policy.parse_retry_after("5") == pytest.approx(5.0)
    assert retry_policy.parse_retry_after("120") == pytest.approx(120.0)


def test_parse_retry_after_integer_object():
    assert retry_policy.parse_retry_after(7) == pytest.approx(7.0)


def test_parse_retry_after_zero():
    assert retry_policy.parse_retry_after("0") == pytest.approx(0.0)


def test_parse_retry_after_surrounding_whitespace_is_stripped():
    assert retry_policy.parse_retry_after("  30  ") == pytest.approx(30.0)


def test_parse_retry_after_negative_is_clamped_to_zero():
    assert retry_policy.parse_retry_after("-1") == pytest.approx(0.0)
    assert retry_policy.parse_retry_after(-500) == pytest.approx(0.0)


@pytest.mark.parametrize(
    "value",
    [
        "abc",
        "3.5",
        "5s",
        "1,000",
        "Wed, 21 Oct 2015 07:28:00 GMT",
        "one",
        "--3",
        "0x10",
        3.5,
    ],
)
def test_parse_retry_after_non_integer_returns_none(value):
    assert retry_policy.parse_retry_after(value) is None


def test_parse_retry_after_returns_float_type():
    result = retry_policy.parse_retry_after("10")
    assert isinstance(result, float)


def test_parse_retry_after_now_is_ignored():
    assert retry_policy.parse_retry_after("10", now=0.0) == pytest.approx(10.0)
    assert retry_policy.parse_retry_after("10", now=1_000_000.0) == pytest.approx(10.0)
    assert retry_policy.parse_retry_after(None, now=42.0) is None


def test_parse_retry_after_large_value():
    assert retry_policy.parse_retry_after("86400") == pytest.approx(86400.0)


def test_parse_retry_after_result_is_never_negative():
    for value in ("-1", "-9999", 0, "0", 12):
        result = retry_policy.parse_retry_after(value)
        assert result is not None
        assert result >= 0.0


# ---------------------------------------------------------------------------
# integration-flavoured checks
# ---------------------------------------------------------------------------


def test_retry_sequence_delays_for_a_503():
    delays = []
    attempt = 1
    while retry_policy.should_retry(503, attempt):
        delays.append(retry_policy.backoff_delay(attempt))
        attempt += 1
    assert delays == [pytest.approx(d) for d in (0.5, 1.0, 2.0, 4.0)]


def test_retry_after_header_overrides_are_comparable_to_backoff():
    header = retry_policy.parse_retry_after("2")
    computed = retry_policy.backoff_delay(1)
    assert header > computed
    assert max(header, computed) == pytest.approx(2.0)