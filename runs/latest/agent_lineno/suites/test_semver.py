import functools

import pytest

import semver


def test_parse_plain():
    assert semver.parse("1.2.3") == (1, 2, 3, ())


def test_parse_all_zeros():
    assert semver.parse("0.0.0") == (0, 0, 0, ())


def test_parse_multi_digit_components():
    assert semver.parse("10.20.30") == (10, 20, 30, ())


def test_parse_components_ending_in_zero_allowed():
    assert semver.parse("100.10.20") == (100, 10, 20, ())


def test_parse_single_prerelease_identifier():
    assert semver.parse("1.0.0-alpha") == (1, 0, 0, ("alpha",))


def test_parse_multi_prerelease_identifiers():
    assert semver.parse("1.2.3-alpha.1.beta") == (1, 2, 3, ("alpha", "1", "beta"))


def test_parse_prerelease_is_tuple_of_strings():
    pre = semver.parse("1.2.3-1.2")[3]
    assert isinstance(pre, tuple)
    assert pre == ("1", "2")


def test_parse_prerelease_only_first_hyphen_splits():
    assert semver.parse("1.0.0-alpha-beta.2") == (1, 0, 0, ("alpha-beta", "2"))


def test_parse_rejects_non_string():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(None)
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(123)
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(b"1.2.3")


def test_parse_rejects_empty_string():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse("")


def test_parse_rejects_build_metadata():
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse("1.2.3+sha")
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse("1.2.3+")
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse("+1.2.3")


def test_parse_rejects_too_few_components():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("1.2")
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("1")


def test_parse_rejects_too_many_components():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("1.2.3.4")


def test_parse_rejects_non_numeric_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1.2.x")
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("a.b.c")


def test_parse_rejects_empty_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1..3")
    with pytest.raises(ValueError, match="numeric"):
        semver.parse(".1.2")


def test_parse_rejects_leading_zeros():
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("01.2.3")
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("1.02.3")
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("1.2.00")


def test_parse_rejects_empty_prerelease():
    with pytest.raises(ValueError, match="empty prerelease"):
        semver.parse("1.2.3-")


def test_parse_rejects_empty_prerelease_identifier():
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse("1.2.3-a..b")
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse("1.2.3-.a")
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse("1.2.3-a.")


def test_parse_rejects_leading_hyphen():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("-1.2.3")


def test_pre_key_numeric():
    assert semver._pre_key("0") == (0, 0, "")
    assert semver._pre_key("12") == (0, 12, "")


def test_pre_key_alphanumeric():
    assert semver._pre_key("alpha") == (1, 0, "alpha")
    assert semver._pre_key("1a") == (1, 0, "1a")


def test_pre_key_numeric_below_alphanumeric():
    assert semver._pre_key("999") < semver._pre_key("alpha")
    assert semver._pre_key("999") < semver._pre_key("0a")


def test_pre_key_numeric_ordering_is_numeric():
    assert semver._pre_key("2") < semver._pre_key("10")


def test_compare_equal_plain():
    assert semver.compare("1.2.3", "1.2.3") == 0


def test_compare_equal_with_prerelease():
    assert semver.compare("1.2.3-a.b", "1.2.3-a.b") == 0


def test_compare_major():
    assert semver.compare("1.0.0", "2.0.0") == -1
    assert semver.compare("2.0.0", "1.0.0") == 1
    assert semver.compare("2.0.0", "1.9.9") == 1


def test_compare_minor():
    assert semver.compare("1.1.0", "1.2.0") == -1
    assert semver.compare("1.2.0", "1.1.0") == 1


def test_compare_patch():
    assert semver.compare("1.2.3", "1.2.4") == -1
    assert semver.compare("1.2.4", "1.2.3") == 1


def test_compare_core_numeric_not_lexicographic():
    assert semver.compare("2.0.0", "10.0.0") == -1
    assert semver.compare("1.2.0", "1.10.0") == -1
    assert semver.compare("1.0.2", "1.0.10") == -1


def test_compare_core_differs_ignores_prerelease():
    assert semver.compare("1.0.0-zzz", "1.0.1") == -1
    assert semver.compare("1.0.1", "1.0.0-zzz") == 1


def test_compare_prerelease_below_release():
    assert semver.compare("1.0.0-alpha", "1.0.0") == -1
    assert semver.compare("1.0.0", "1.0.0-alpha") == 1


def test_compare_prerelease_identifiers_alphabetically():
    assert semver.compare("1.0.0-alpha", "1.0.0-beta") == -1
    assert semver.compare("1.0.0-beta", "1.0.0-alpha") == 1


def test_compare_prerelease_numeric_identifiers():
    assert semver.compare("1.0.0-2", "1.0.0-10") == -1
    assert semver.compare("1.0.0-10", "1.0.0-2") == 1


def test_compare_prerelease_numeric_below_alphanumeric():
    assert semver.compare("1.0.0-999", "1.0.0-alpha") == -1
    assert semver.compare("1.0.0-alpha", "1.0.0-999") == 1


def test_compare_prerelease_left_to_right():
    assert semver.compare("1.0.0-alpha.1", "1.0.0-alpha.2") == -1
    assert semver.compare("1.0.0-alpha.2", "1.0.0-alpha.1") == 1
    # first differing identifier decides, even if later ones would disagree
    assert semver.compare("1.0.0-b.1", "1.0.0-a.9") == 1
    assert semver.compare("1.0.0-a.9", "1.0.0-b.1") == -1


def test_compare_shorter_prerelease_sorts_below():
    assert semver.compare("1.0.0-alpha", "1.0.0-alpha.1") == -1
    assert semver.compare("1.0.0-alpha.1", "1.0.0-alpha") == 1
    assert semver.compare("1.0.0-a.b", "1.0.0-a.b.c") == -1
    assert semver.compare("1.0.0-a.b.c", "1.0.0-a.b") == 1


def test_compare_equal_length_equal_prerelease_returns_zero():
    assert semver.compare("1.0.0-alpha.1.x", "1.0.0-alpha.1.x") == 0


def test_compare_propagates_parse_errors():
    with pytest.raises(ValueError):
        semver.compare("1.0", "1.0.0")
    with pytest.raises(ValueError):
        semver.compare("1.0.0", "1.0.0+build")


def test_compare_returns_exact_ints():
    for result in (
        semver.compare("1.0.0", "1.0.0"),
        semver.compare("1.0.0", "1.0.1"),
        semver.compare("1.0.1", "1.0.0"),
    ):
        assert isinstance(result, int)
        assert result in (-1, 0, 1)


def test_sorting_semver_spec_example_order():
    ordered = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-alpha.beta",
        "1.0.0-beta",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0-rc.1",
        "1.0.0",
        "1.0.1",
        "1.1.0",
        "2.0.0",
    ]
    shuffled = list(reversed(ordered))
    assert sorted(shuffled, key=functools.cmp_to_key(semver.compare)) == ordered


def test_compare_antisymmetry():
    versions = ["1.0.0", "1.0.0-1", "1.0.0-a", "1.0.0-a.1", "0.9.9", "1.0.1-a"]
    for a in versions:
        for b in versions:
            assert semver.compare(a, b) == -semver.compare(b, a)