import pytest

import duration


SPEC_VIOLATIONS = []


# ---------------------------------------------------------------- parse: basic

@pytest.mark.parametrize(
    "text,expected",
    [
        ("1s", 1),
        ("59s", 59),
        ("1m", 60),
        ("2m", 120),
        ("1h", 3600),
        ("1d", 86400),
        ("1w", 604800),
        ("0s", 0),
        ("0m", 0),
        ("0w", 0),
    ],
)
def test_parse_single_units(text, expected):
    assert duration.parse(text) == expected


def test_parse_unit_table_values():
    assert duration.parse("1w") == 7 * duration.parse("1d")
    assert duration.parse("1d") == 24 * duration.parse("1h")
    assert duration.parse("1h") == 60 * duration.parse("1m")
    assert duration.parse("1m") == 60 * duration.parse("1s")


def test_parse_combined():
    assert duration.parse("1h30m") == 5400


def test_parse_all_units_together():
    assert duration.parse("1w2d3h4m5s") == 604800 + 2 * 86400 + 3 * 3600 + 4 * 60 + 5


def test_parse_components_are_summed_not_replaced():
    assert duration.parse("1m1s") == 61
    assert duration.parse("1h1m1s") == 3661
    assert duration.parse("1h1s") == 3601


def test_parse_units_may_appear_in_any_order():
    assert duration.parse("30m1h") == 5400
    assert duration.parse("5s1w") == 604805


def test_parse_multi_digit_numbers():
    assert duration.parse("90m") == 5400
    assert duration.parse("120s") == 120
    assert duration.parse("100h") == 360000


def test_parse_ignores_whitespace():
    assert duration.parse("2d 4h") == 2 * 86400 + 4 * 3600
    assert duration.parse("  1h   30m  ") == 5400
    assert duration.parse("1h\t30m\n") == 5400


def test_parse_leading_minus_negates_whole_duration():
    assert duration.parse("-1h") == -3600
    assert duration.parse("-1h30m") == -5400
    assert duration.parse("-0s") == 0


def test_parse_minus_with_whitespace():
    assert duration.parse(" - 1h 30m ") == -5400


def test_parse_no_sign_is_positive():
    assert duration.parse("1h30m") > 0


# ---------------------------------------------------------------- parse: errors

def test_parse_empty_string():
    with pytest.raises(ValueError) as exc:
        duration.parse("")
    assert "empty" in str(exc.value)


def test_parse_only_whitespace():
    with pytest.raises(ValueError) as exc:
        duration.parse("   \t\n ")
    assert "empty" in str(exc.value)


def test_parse_only_minus():
    with pytest.raises(ValueError) as exc:
        duration.parse("-")
    assert "empty" in str(exc.value)


def test_parse_bare_number_is_invalid():
    with pytest.raises(ValueError) as exc:
        duration.parse("5")
    assert "trailing number" in str(exc.value)


def test_parse_trailing_number_after_valid_component():
    with pytest.raises(ValueError) as exc:
        duration.parse("1h30")
    assert "trailing number" in str(exc.value)


def test_parse_unknown_unit():
    with pytest.raises(ValueError) as exc:
        duration.parse("5x")
    assert "unknown unit" in str(exc.value)
    assert "x" in str(exc.value)


def test_parse_is_case_sensitive():
    with pytest.raises(ValueError):
        duration.parse("1H")
    with pytest.raises(ValueError):
        duration.parse("1S")


def test_parse_unit_without_number():
    with pytest.raises(ValueError) as exc:
        duration.parse("h")
    assert "unit without a number" in str(exc.value)


def test_parse_unit_immediately_after_unit():
    with pytest.raises(ValueError) as exc:
        duration.parse("1hm")
    assert "unit without a number" in str(exc.value)


def test_parse_repeated_unit():
    with pytest.raises(ValueError) as exc:
        duration.parse("1h2h")
    assert "repeated unit" in str(exc.value)
    assert "h" in str(exc.value)


def test_parse_repeated_unit_non_adjacent():
    with pytest.raises(ValueError) as exc:
        duration.parse("1h30m2h")
    assert "repeated unit" in str(exc.value)


def test_parse_repeated_unit_takes_priority_over_zero_value():
    with pytest.raises(ValueError):
        duration.parse("0s0s")


def test_parse_internal_minus_is_unknown_unit():
    with pytest.raises(ValueError) as exc:
        duration.parse("1h-30m")
    assert "unknown unit" in str(exc.value)


def test_parse_plus_sign_rejected():
    with pytest.raises(ValueError):
        duration.parse("+1h")


@pytest.mark.parametrize("bad", [None, 5, 5.0, True, ["1h"], b"1h", ("1h",)])
def test_parse_non_string(bad):
    with pytest.raises(ValueError) as exc:
        duration.parse(bad)
    assert "string" in str(exc.value)


def test_parse_fractional_rejected():
    with pytest.raises(ValueError):
        duration.parse("1.5h")


# --------------------------------------------------------- format_short: basic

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
        (3601, "1h1s"),
        (3661, "1h1m1s"),
        (86400, "1d"),
        (604800, "1w"),
        (5400, "1h30m"),
    ],
)
def test_format_short_positive(seconds, expected):
    assert duration.format_short(seconds) == expected


def test_format_short_omits_zero_components():
    assert duration.format_short(3600 + 5) == "1h5s"
    assert duration.format_short(86400 + 60) == "1d1m"
    assert "0" not in duration.format_short(604800 + 1)


def test_format_short_uses_largest_units_first():
    assert duration.format_short(604800 + 2 * 86400 + 3 * 3600 + 4 * 60 + 5) == "1w2d3h4m5s"


def test_format_short_boundaries():
    assert duration.format_short(59) == "59s"
    assert duration.format_short(3599) == "59m59s"
    assert duration.format_short(86399) == "23h59m59s"
    assert duration.format_short(604799) == "6d23h59m59s"


def test_format_short_does_not_wrap_to_next_unit():
    assert duration.format_short(7 * 604800) == "7w"
    assert duration.format_short(10 * 86400) == "1w3d"


def test_format_short_negative():
    assert duration.format_short(-1) == "-1s"
    assert duration.format_short(-5400) == "-1h30m"
    assert duration.format_short(-604800) == "-1w"
    assert duration.format_short(-90) == "-1m30s"


def test_format_short_positive_has_no_sign():
    assert not duration.format_short(5400).startswith("-")
    assert not duration.format_short(0).startswith("-")


@pytest.mark.parametrize("bad", [1.0, "60", None, [60], 1.5])
def test_format_short_non_integer(bad):
    with pytest.raises(ValueError) as exc:
        duration.format_short(bad)
    assert "integer" in str(exc.value)


@pytest.mark.parametrize("bad", [True, False])
def test_format_short_rejects_bool(bad):
    with pytest.raises(ValueError) as exc:
        duration.format_short(bad)
    assert "integer" in str(exc.value)


def test_format_short_accepts_large_ints():
    assert duration.format_short(604800 * 1000) == "1000w"


# --------------------------------------------------------------- round trips

@pytest.mark.parametrize(
    "seconds",
    [0, 1, 59, 60, 61, 3599, 3600, 86399, 86400, 604799, 604800, 1234567, -1, -86401],
)
def test_round_trip_format_then_parse(seconds):
    assert duration.parse(duration.format_short(seconds)) == seconds


@pytest.mark.parametrize("text", ["1h30m", "2d4h", "1w2d3h4m5s", "-1h30m", "0s"])
def test_round_trip_parse_then_format(text):
    assert duration.format_short(duration.parse(text)) == text.replace(" ", "")