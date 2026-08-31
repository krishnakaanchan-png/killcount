import pytest

import duration

ALL_UNITS_SECONDS = 604800 + 86400 + 3600 + 60 + 1  # 694861


def test_parse_single_units_exact_values():
    assert duration.parse("1w") == 604800
    assert duration.parse("1d") == 86400
    assert duration.parse("1h") == 3600
    assert duration.parse("1m") == 60
    assert duration.parse("1s") == 1


def test_parse_multi_digit_number():
    assert duration.parse("10m") == 600
    assert duration.parse("123s") == 123
    assert duration.parse("100h") == 360000


def test_parse_combined_components():
    assert duration.parse("1h30m") == 5400
    assert duration.parse("2d4h") == 187200
    assert duration.parse("1w1d1h1m1s") == 694861


def test_parse_units_in_any_order():
    assert duration.parse("30m1h") == 5400
    assert duration.parse("1s1w") == 604801


def test_parse_ignores_whitespace_everywhere():
    assert duration.parse("  1h 30m  ") == 5400
    assert duration.parse("1 h") == 3600
    assert duration.parse("\t2d\n4h") == 187200


def test_parse_zero_components():
    assert duration.parse("0s") == 0
    assert duration.parse("0h0m0s") == 0
    assert duration.parse("0h5s") == 5


def test_parse_negative():
    assert duration.parse("-1h") == -3600
    assert duration.parse("-1h30m") == -5400
    assert duration.parse("- 1s") == -1
    assert duration.parse("-1w") == -604800


def test_parse_rejects_non_string():
    for bad in (None, 60, 1.5, [], True):
        with pytest.raises(ValueError, match="must be a string"):
            duration.parse(bad)


def test_parse_rejects_empty():
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("")
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("   ")
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse("-")
    with pytest.raises(ValueError, match="empty duration"):
        duration.parse(" - ")


def test_parse_rejects_bare_number():
    with pytest.raises(ValueError, match="trailing number without a unit"):
        duration.parse("5")
    with pytest.raises(ValueError, match="trailing number without a unit"):
        duration.parse("1h30")
    with pytest.raises(ValueError, match="trailing number without a unit"):
        duration.parse("-7")


def test_parse_rejects_unknown_unit():
    with pytest.raises(ValueError, match=r"unknown unit: x"):
        duration.parse("1x")
    with pytest.raises(ValueError, match=r"unknown unit: H"):
        duration.parse("1H")
    with pytest.raises(ValueError, match=r"unknown unit: \+"):
        duration.parse("1+")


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
    with pytest.raises(ValueError, match="repeated unit: s"):
        duration.parse("1s2m3s")
    with pytest.raises(ValueError, match="repeated unit: m"):
        duration.parse("1m 1m")


def test_format_short_zero():
    assert duration.format_short(0) == "0s"


def test_format_short_single_units():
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
    assert duration.format_short(86460) == "1d1m"
    assert duration.format_short(604801) == "1w1s"


def test_format_short_all_units():
    assert duration.format_short(ALL_UNITS_SECONDS) == "1w1d1h1m1s"


def test_format_short_multi_digit_counts():
    assert duration.format_short(90) == "1m30s"
    assert duration.format_short(4500) == "1h15m"
    assert duration.format_short(1209600) == "2w"


def test_format_short_negative():
    assert duration.format_short(-1) == "-1s"
    assert duration.format_short(-90) == "-1m30s"
    assert duration.format_short(-ALL_UNITS_SECONDS) == "-1w1d1h1m1s"


def test_format_short_rejects_bool():
    with pytest.raises(ValueError, match="must be an integer"):
        duration.format_short(True)
    with pytest.raises(ValueError, match="must be an integer"):
        duration.format_short(False)


def test_format_short_rejects_non_integer():
    for bad in (1.0, "60", None, [1], 1 + 0j):
        with pytest.raises(ValueError, match="must be an integer"):
            duration.format_short(bad)


def test_round_trip():
    for value in (1, 59, 60, 61, 3599, 3600, 86399, 86400, 604800,
                  ALL_UNITS_SECONDS, -5400):
        assert duration.parse(duration.format_short(value)) == value