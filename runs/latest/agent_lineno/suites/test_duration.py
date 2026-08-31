import pytest

import duration


def test_units_table():
    assert duration._UNITS == {"w": 604800, "d": 86400, "h": 3600, "m": 60, "s": 1}
    assert list(duration._UNITS) == ["w", "d", "h", "m", "s"]


def test_parse_single_units():
    assert duration.parse("1w") == 604800
    assert duration.parse("1d") == 86400
    assert duration.parse("1h") == 3600
    assert duration.parse("1m") == 60
    assert duration.parse("1s") == 1


def test_parse_multiples():
    assert duration.parse("2w") == 1209600
    assert duration.parse("3d") == 259200
    assert duration.parse("10h") == 36000
    assert duration.parse("45m") == 2700
    assert duration.parse("90s") == 90


def test_parse_combined():
    assert duration.parse("1h30m") == 5400
    assert duration.parse("2d 4h") == 187200
    assert duration.parse("1w1d1h1m1s") == 694861


def test_parse_any_order():
    assert duration.parse("30m1h") == 5400
    assert duration.parse("1s1w") == 604801


def test_parse_whitespace_ignored_everywhere():
    assert duration.parse("  1 h 3 0 m  ") == 5400
    assert duration.parse("\t2d\n4h ") == 187200


def test_parse_zero_values():
    assert duration.parse("0s") == 0
    assert duration.parse("0h0m0s") == 0
    assert duration.parse("0h5m") == 300


def test_parse_multidigit_number():
    assert duration.parse("100s") == 100
    assert duration.parse("120m") == 7200


def test_parse_negative():
    assert duration.parse("-1h") == -3600
    assert duration.parse("-1h30m") == -5400
    assert duration.parse("  -  2d") == -172800
    assert duration.parse("-0s") == 0


def test_parse_positive_is_not_negated():
    assert duration.parse("1h") == 3600
    assert duration.parse("5m") > 0


def test_parse_rejects_non_string():
    for bad in (60, None, 1.5, ["1h"], b"1h"):
        with pytest.raises(ValueError, match="duration must be a string"):
            duration.parse(bad)


def test_parse_rejects_empty():
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("")
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("    ")


def test_parse_rejects_bare_minus():
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("-")
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("  -  ")


def test_parse_rejects_bare_number():
    with pytest.raises(ValueError, match="trailing number without a unit"):
        duration.parse("5")
    with pytest.raises(ValueError, match="trailing number without a unit"):
        duration.parse("-5")
    with pytest.raises(ValueError, match="trailing number without a unit"):
        duration.parse("1h30")


def test_parse_rejects_unknown_unit():
    with pytest.raises(ValueError, match=r"unknown unit: x"):
        duration.parse("1x")
    with pytest.raises(ValueError, match=r"unknown unit: H"):
        duration.parse("1H")
    with pytest.raises(ValueError, match=r"unknown unit: \+"):
        duration.parse("1+")
    with pytest.raises(ValueError, match=r"unknown unit: -"):
        duration.parse("1h-2m")


def test_parse_unknown_unit_beats_missing_number():
    with pytest.raises(ValueError, match=r"unknown unit: x"):
        duration.parse("x")


def test_parse_rejects_unit_without_number():
    with pytest.raises(ValueError, match="unit without a number"):
        duration.parse("h")
    with pytest.raises(ValueError, match="unit without a number"):
        duration.parse("1hm")
    with pytest.raises(ValueError, match="unit without a number"):
        duration.parse("-s")


def test_parse_rejects_repeated_unit():
    with pytest.raises(ValueError, match="repeated unit: h"):
        duration.parse("1h1h")
    with pytest.raises(ValueError, match="repeated unit: m"):
        duration.parse("1h2m3m")
    with pytest.raises(ValueError, match="repeated unit: s"):
        duration.parse("0s0s")


def test_format_short_zero():
    assert duration.format_short(0) == "0s"


def test_format_short_exact_unit_boundaries():
    assert duration.format_short(1) == "1s"
    assert duration.format_short(60) == "1m"
    assert duration.format_short(3600) == "1h"
    assert duration.format_short(86400) == "1d"
    assert duration.format_short(604800) == "1w"


def test_format_short_just_below_boundaries():
    assert duration.format_short(59) == "59s"
    assert duration.format_short(3599) == "59m59s"
    assert duration.format_short(86399) == "23h59m59s"
    assert duration.format_short(604799) == "6d23h59m59s"


def test_format_short_omits_zero_components():
    assert duration.format_short(3601) == "1h1s"
    assert duration.format_short(604801) == "1w1s"
    assert duration.format_short(86460) == "1d1m"


def test_format_short_largest_units_first():
    assert duration.format_short(694861) == "1w1d1h1m1s"
    assert duration.format_short(5400) == "1h30m"


def test_format_short_negative():
    assert duration.format_short(-1) == "-1s"
    assert duration.format_short(-3600) == "-1h"
    assert duration.format_short(-5400) == "-1h30m"
    assert duration.format_short(-694861) == "-1w1d1h1m1s"


def test_format_short_positive_has_no_sign():
    assert duration.format_short(5400)[0] != "-"
    assert duration.format_short(1) == "1s"


def test_format_short_rejects_bool():
    with pytest.raises(ValueError, match="seconds must be an integer"):
        duration.format_short(True)
    with pytest.raises(ValueError, match="seconds must be an integer"):
        duration.format_short(False)


def test_format_short_rejects_non_int():
    for bad in (1.0, 1.5, "60", None, [60]):
        with pytest.raises(ValueError, match="seconds must be an integer"):
            duration.format_short(bad)


def test_format_short_accepts_large_int():
    assert duration.format_short(10 ** 7) == "16w3d17h46m40s"
    assert duration.format_short(-10 ** 7) == "-16w3d17h46m40s"


def test_round_trip():
    for value in (0, 1, 59, 60, 3599, 3600, 86400, 604801, 694861, -5400, -1):
        assert duration.parse(duration.format_short(value)) == value