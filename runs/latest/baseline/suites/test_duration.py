"""Tests for the duration module."""

import pytest

import duration


SPEC_VIOLATIONS = [
    "format_short: docstring promises ValueError only when `seconds` is not an "
    "integer, but booleans (which are instances of int) are rejected as well.",
]


# ---------------------------------------------------------------------------
# parse - valid inputs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1s", 1),
        ("1m", 60),
        ("1h", 3600),
        ("1d", 86400),
        ("1w", 604800),
    ],
)
def test_parse_single_units(text, expected):
    assert duration.parse(text) == expected


def test_parse_combined_units():
    assert duration.parse("1h30m") == 5400


def test_parse_with_internal_whitespace():
    assert duration.parse("2d 4h") == 2 * 86400 + 4 * 3600


def test_parse_ignores_surrounding_and_repeated_whitespace():
    assert duration.parse("  1h   30m  ") == 5400


def test_parse_ignores_whitespace_inside_component():
    assert duration.parse("1 h") == 3600


def test_parse_ignores_tabs_and_newlines():
    assert duration.parse("\t1h\n30m ") == 5400


def test_parse_units_may_appear_in_any_order():
    assert duration.parse("30m1h") == 5400
    assert duration.parse("5s2w") == 5 + 2 * 604800


def test_parse_all_units_together():
    text = "1w2d3h4m5s"
    expected = 604800 + 2 * 86400 + 3 * 3600 + 4 * 60 + 5
    assert duration.parse(text) == expected


def test_parse_zero_components():
    assert duration.parse("0s") == 0
    assert duration.parse("0h0m0s") == 0


def test_parse_leading_zeros_allowed():
    assert duration.parse("007m") == 420


def test_parse_multi_digit_numbers():
    assert duration.parse("120m") == 7200
    assert duration.parse("1000s") == 1000


def test_parse_large_value():
    assert duration.parse("999999w") == 999999 * 604800


def test_parse_negative_duration():
    assert duration.parse("-1h") == -3600


def test_parse_negative_multi_component():
    assert duration.parse("-1h30m") == -5400


def test_parse_negative_with_whitespace_after_sign():
    assert duration.parse("- 2m") == -120


def test_parse_negative_zero_is_zero():
    result = duration.parse("-0s")
    assert result == 0


def test_parse_returns_int():
    assert isinstance(duration.parse("1h"), int)


# ---------------------------------------------------------------------------
# parse - invalid inputs
# ---------------------------------------------------------------------------


def test_parse_empty_string_raises():
    with pytest.raises(ValueError):
        duration.parse("")


def test_parse_whitespace_only_raises():
    with pytest.raises(ValueError):
        duration.parse("   ")


def test_parse_only_minus_raises():
    with pytest.raises(ValueError):
        duration.parse("-")


def test_parse_minus_and_whitespace_raises():
    with pytest.raises(ValueError):
        duration.parse("-  ")


def test_parse_bare_number_raises():
    with pytest.raises(ValueError):
        duration.parse("5")


def test_parse_trailing_number_raises():
    with pytest.raises(ValueError):
        duration.parse("1h30")


def test_parse_unit_without_number_raises():
    with pytest.raises(ValueError):
        duration.parse("h")


def test_parse_unit_without_number_mid_string_raises():
    with pytest.raises(ValueError):
        duration.parse("1hm")


def test_parse_unknown_unit_raises():
    with pytest.raises(ValueError):
        duration.parse("1y")


def test_parse_uppercase_unit_raises():
    with pytest.raises(ValueError):
        duration.parse("1H")


def test_parse_repeated_unit_raises():
    with pytest.raises(ValueError):
        duration.parse("1h1h")


def test_parse_repeated_unit_non_adjacent_raises():
    with pytest.raises(ValueError):
        duration.parse("1h30m2h")


def test_parse_embedded_minus_raises():
    with pytest.raises(ValueError):
        duration.parse("1h-30m")


def test_parse_plus_sign_raises():
    with pytest.raises(ValueError):
        duration.parse("+1h")


def test_parse_float_text_raises():
    with pytest.raises(ValueError):
        duration.parse("1.5h")


def test_parse_double_negative_raises():
    with pytest.raises(ValueError):
        duration.parse("--1h")


@pytest.mark.parametrize("bad", [None, 5, 1.0, ["1h"], b"1h", {"h": 1}])
def test_parse_non_string_raises(bad):
    with pytest.raises(ValueError):
        duration.parse(bad)


def test_parse_error_messages_are_informative():
    with pytest.raises(ValueError, match="unknown unit"):
        duration.parse("1y")
    with pytest.raises(ValueError, match="repeated unit"):
        duration.parse("1h2h")
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("")


# ---------------------------------------------------------------------------
# format_short
# ---------------------------------------------------------------------------


def test_format_short_zero():
    assert duration.format_short(0) == "0s"


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (1, "1s"),
        (59, "59s"),
        (60, "1m"),
        (61, "1m1s"),
        (3600, "1h"),
        (5400, "1h30m"),
        (86400, "1d"),
        (604800, "1w"),
    ],
)
def test_format_short_basic(seconds, expected):
    assert duration.format_short(seconds) == expected


def test_format_short_omits_zero_components():
    assert duration.format_short(3601) == "1h1s"
    assert duration.format_short(86401) == "1d1s"


def test_format_short_all_units():
    seconds = 604800 + 2 * 86400 + 3 * 3600 + 4 * 60 + 5
    assert duration.format_short(seconds) == "1w2d3h4m5s"


def test_format_short_largest_unit_first():
    assert duration.format_short(694861) == "1w1d1h1m1s"


def test_format_short_negative():
    assert duration.format_short(-1) == "-1s"
    assert duration.format_short(-5400) == "-1h30m"
    assert duration.format_short(-604800) == "-1w"


def test_format_short_negative_zero_component_omitted():
    assert duration.format_short(-3601) == "-1h1s"


def test_format_short_large_value():
    seconds = 1000 * 604800
    assert duration.format_short(seconds) == "1000w"


def test_format_short_returns_str():
    assert isinstance(duration.format_short(90), str)


@pytest.mark.parametrize("bad", [1.0, "60", None, [60], 60 + 0j])
def test_format_short_non_integer_raises(bad):
    with pytest.raises(ValueError):
        duration.format_short(bad)


def test_format_short_error_message():
    with pytest.raises(ValueError, match="integer"):
        duration.format_short(1.5)


def test_format_short_never_contains_unknown_units():
    text = duration.format_short(1234567)
    for ch in text:
        assert ch.isdigit() or ch in duration._UNITS or ch == "-"


# ---------------------------------------------------------------------------
# round trips
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "seconds",
    [0, 1, 59, 60, 61, 3599, 3600, 3661, 86399, 86400, 604800, 1234567, -1, -3661, -604801],
)
def test_round_trip_format_then_parse(seconds):
    assert duration.parse(duration.format_short(seconds)) == seconds


@pytest.mark.parametrize(
    "text",
    ["1s", "1m", "1h", "1d", "1w", "1h30m", "1w2d3h4m5s", "-1h30m"],
)
def test_round_trip_parse_then_format(text):
    assert duration.format_short(duration.parse(text)) == text


def test_round_trip_normalises_non_canonical_input():
    assert duration.format_short(duration.parse("90m")) == "1h30m"
    assert duration.format_short(duration.parse("30m1h")) == "1h30m"


# ---------------------------------------------------------------------------
# module constants
# ---------------------------------------------------------------------------


def test_units_table_values():
    assert duration._UNITS == {
        "w": 604800,
        "d": 86400,
        "h": 3600,
        "m": 60,
        "s": 1,
    }


def test_units_table_is_ordered_largest_first():
    sizes = list(duration._UNITS.values())
    assert sizes == sorted(sizes, reverse=True)