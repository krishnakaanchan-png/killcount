import pytest

import semver


# ---------------------------------------------------------------- parse: happy


def test_parse_simple_core():
    assert semver.parse("1.2.3") == (1, 2, 3, ())


def test_parse_all_zeros():
    assert semver.parse("0.0.0") == (0, 0, 0, ())


def test_parse_multi_digit_components_with_trailing_zero():
    assert semver.parse("10.20.30") == (10, 20, 30, ())


def test_parse_large_components():
    assert semver.parse("123.456.789") == (123, 456, 789, ())


def test_parse_single_prerelease_identifier():
    assert semver.parse("1.0.0-alpha") == (1, 0, 0, ("alpha",))


def test_parse_dotted_prerelease_identifiers():
    assert semver.parse("1.0.0-alpha.1.beta") == (1, 0, 0, ("alpha", "1", "beta"))


def test_parse_prerelease_is_tuple_of_strings():
    result = semver.parse("2.3.4-rc.2")
    assert isinstance(result, tuple)
    assert isinstance(result[3], tuple)
    assert result[3] == ("rc", "2")


def test_parse_no_prerelease_gives_empty_tuple():
    assert semver.parse("1.2.3")[3] == ()


def test_parse_prerelease_may_contain_hyphens_after_first():
    # only the first "-" separates core from prerelease
    assert semver.parse("1.2.3-alpha-beta.1") == (1, 2, 3, ("alpha-beta", "1"))


def test_parse_numeric_prerelease_kept_as_string():
    assert semver.parse("1.2.3-0") == (1, 2, 3, ("0",))


# --------------------------------------------------------------- parse: errors


def test_parse_empty_string():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse("")


def test_parse_none():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(None)


def test_parse_integer_input():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(123)


def test_parse_float_input():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(1.5)


def test_parse_list_input():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(["1.2.3"])


def test_parse_tuple_input():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse((1, 2, 3))


def test_parse_rejects_build_metadata():
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse("1.2.3+sha")


def test_parse_rejects_build_metadata_with_prerelease():
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse("1.2.3-alpha+001")


def test_parse_rejects_build_metadata_anywhere():
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse("+")


def test_parse_too_few_components():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("1.2")


def test_parse_one_component():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("1")


def test_parse_too_many_components():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("1.2.3.4")


def test_parse_leading_hyphen_has_empty_core():
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse("-1.2.3")


def test_parse_non_numeric_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1.2.x")


def test_parse_non_numeric_first_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("a.2.3")


def test_parse_empty_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1..3")


def test_parse_empty_trailing_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1.2.")


def test_parse_hyphen_before_patch_empties_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1.2.-3")


def test_parse_whitespace_component():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1. 2.3")


def test_parse_leading_zero_major():
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("01.2.3")


def test_parse_leading_zero_minor():
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("1.02.3")


def test_parse_leading_zero_patch():
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("1.2.03")


def test_parse_double_zero_component():
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("00.1.2")


def test_parse_long_leading_zero_component():
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse("0001.2.3")


def test_parse_zero_component_allowed_alone():
    # a bare "0" is not a leading-zero violation
    assert semver.parse("0.0.0-0") == (0, 0, 0, ("0",))


def test_parse_empty_prerelease():
    with pytest.raises(ValueError, match="empty prerelease"):
        semver.parse("1.2.3-")


def test_parse_empty_prerelease_identifier_leading_dot():
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse("1.2.3-.1")


def test_parse_empty_prerelease_identifier_middle():
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse("1.2.3-alpha..1")


def test_parse_empty_prerelease_identifier_trailing():
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse("1.2.3-alpha.")


# ------------------------------------------------------------------- _pre_key


def test_pre_key_numeric():
    assert semver._pre_key("7") == (0, 7, "")


def test_pre_key_numeric_zero():
    assert semver._pre_key("0") == (0, 0, "")


def test_pre_key_alphanumeric():
    assert semver._pre_key("alpha") == (1, 0, "alpha")


def test_pre_key_alphanumeric_mixed():
    assert semver._pre_key("1a") == (1, 0, "1a")


def test_pre_key_numeric_sorts_below_alphanumeric():
    assert semver._pre_key("999") < semver._pre_key("alpha")
    assert semver._pre_key("999") < semver._pre_key("0a")


def test_pre_key_numeric_compares_by_value_not_text():
    assert semver._pre_key("2") < semver._pre_key("10")


def test_pre_key_ignores_numeric_leading_zeros():
    assert semver._pre_key("01") == semver._pre_key("1")


def test_pre_key_alphanumeric_lexicographic():
    assert semver._pre_key("alpha") < semver._pre_key("beta")


# --------------------------------------------------------- compare: core only


def test_compare_identical():
    assert semver.compare("1.2.3", "1.2.3") == 0


def test_compare_identical_with_prerelease():
    assert semver.compare("1.2.3-alpha.1", "1.2.3-alpha.1") == 0


def test_compare_major_lower():
    assert semver.compare("1.0.0", "2.0.0") == -1


def test_compare_major_higher():
    assert semver.compare("2.0.0", "1.0.0") == 1


def test_compare_major_dominates_minor_and_patch():
    assert semver.compare("1.0.0", "0.9.9") == 1
    assert semver.compare("0.9.9", "1.0.0") == -1


def test_compare_minor():
    assert semver.compare("1.2.3", "1.10.0") == -1
    assert semver.compare("1.10.0", "1.2.3") == 1


def test_compare_minor_dominates_patch():
    assert semver.compare("1.2.0", "1.1.99") == 1


def test_compare_patch():
    assert semver.compare("1.2.3", "1.2.4") == -1
    assert semver.compare("1.2.4", "1.2.3") == 1
    assert semver.compare("1.2.9", "1.2.10") == -1


# -------------------------------------------------- compare: prerelease rules


def test_compare_prerelease_below_release():
    assert semver.compare("1.0.0-alpha", "1.0.0") == -1


def test_compare_release_above_prerelease():
    assert semver.compare("1.0.0", "1.0.0-alpha") == 1


def test_compare_prerelease_ignored_when_core_differs():
    assert semver.compare("1.0.0", "1.0.1-alpha") == -1
    assert semver.compare("1.0.1-alpha", "1.0.0") == 1


def test_compare_numeric_prerelease_below_alphanumeric():
    assert semver.compare("1.0.0-1", "1.0.0-alpha") == -1
    assert semver.compare("1.0.0-alpha", "1.0.0-1") == 1


def test_compare_numeric_prerelease_by_value():
    assert semver.compare("1.0.0-2", "1.0.0-10") == -1
    assert semver.compare("1.0.0-10", "1.0.0-2") == 1


def test_compare_alphanumeric_prerelease_lexicographic():
    assert semver.compare("1.0.0-alpha", "1.0.0-beta") == -1
    assert semver.compare("1.0.0-beta", "1.0.0-alpha") == 1


def test_compare_shorter_prerelease_sorts_below():
    assert semver.compare("1.0.0-alpha", "1.0.0-alpha.1") == -1
    assert semver.compare("1.0.0-alpha.1", "1.0.0-alpha") == 1


def test_compare_prerelease_length_difference_of_two():
    assert semver.compare("1.0.0-a", "1.0.0-a.1.2") == -1
    assert semver.compare("1.0.0-a.1.2", "1.0.0-a") == 1


def test_compare_first_differing_identifier_wins():
    # second identifiers would order the other way; first must decide
    assert semver.compare("1.0.0-alpha.9", "1.0.0-beta.1") == -1
    assert semver.compare("1.0.0-beta.1", "1.0.0-alpha.9") == 1


def test_compare_later_identifier_decides_when_prefix_equal():
    assert semver.compare("1.0.0-alpha.1", "1.0.0-alpha.2") == -1
    assert semver.compare("1.0.0-alpha.2", "1.0.0-alpha.1") == 1


def test_compare_equal_length_equal_prerelease_numeric():
    assert semver.compare("1.0.0-1.2", "1.0.0-1.2") == 0


def test_compare_numeric_prerelease_leading_zeros_equal():
    assert semver.compare("1.0.0-01", "1.0.0-1") == 0


def test_compare_semver_spec_ordering_chain():
    chain = [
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
    for i, low in enumerate(chain):
        for high in chain[i + 1:]:
            assert semver.compare(low, high) == -1, (low, high)
            assert semver.compare(high, low) == 1, (high, low)
        assert semver.compare(low, low) == 0


def test_compare_sorting_with_key():
    import functools

    versions = ["1.0.0", "1.0.0-rc.1", "0.9.9", "1.0.0-alpha", "1.0.1"]
    ordered = sorted(versions, key=functools.cmp_to_key(semver.compare))
    assert ordered == ["0.9.9", "1.0.0-alpha", "1.0.0-rc.1", "1.0.0", "1.0.1"]


def test_compare_returns_plain_ints():
    for result in (
        semver.compare("1.0.0", "1.0.0"),
        semver.compare("1.0.0", "1.0.1"),
        semver.compare("1.0.1", "1.0.0"),
    ):
        assert type(result) is int
        assert result in (-1, 0, 1)


def test_compare_propagates_parse_error_left():
    with pytest.raises(ValueError):
        semver.compare("1.0", "1.0.0")


def test_compare_propagates_parse_error_right():
    with pytest.raises(ValueError):
        semver.compare("1.0.0", "1.0.0+sha")