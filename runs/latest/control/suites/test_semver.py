import functools

import pytest

import semver


# ---------------------------------------------------------------- parse: valid


def test_parse_simple():
    assert semver.parse("1.2.3") == (1, 2, 3, ())


def test_parse_all_zeros():
    assert semver.parse("0.0.0") == (0, 0, 0, ())


def test_parse_multi_digit_components():
    assert semver.parse("10.20.30") == (10, 20, 30, ())


def test_parse_component_order_is_major_minor_patch():
    major, minor, patch, pre = semver.parse("1.2.3")
    assert (major, minor, patch) == (1, 2, 3)
    assert pre == ()


def test_parse_zero_components_allowed_singly():
    assert semver.parse("0.1.0") == (0, 1, 0, ())
    assert semver.parse("1.0.2") == (1, 0, 2, ())


def test_parse_single_prerelease_identifier():
    assert semver.parse("1.0.0-alpha") == (1, 0, 0, ("alpha",))


def test_parse_dotted_prerelease_identifiers():
    assert semver.parse("1.0.0-alpha.1.beta") == (1, 0, 0, ("alpha", "1", "beta"))


def test_parse_numeric_prerelease_identifier_kept_as_string():
    assert semver.parse("1.0.0-0") == (1, 0, 0, ("0",))
    assert semver.parse("1.0.0-11") == (1, 0, 0, ("11",))


def test_parse_prerelease_with_extra_hyphens():
    # only the first hyphen separates core from prerelease
    assert semver.parse("1.0.0-alpha-beta.2") == (1, 0, 0, ("alpha-beta", "2"))


def test_parse_prerelease_is_a_tuple():
    result = semver.parse("1.0.0-a.b")
    assert isinstance(result, tuple)
    assert isinstance(result[3], tuple)
    assert len(result) == 4


def test_parse_returns_ints_for_core():
    major, minor, patch, _ = semver.parse("2.3.4")
    assert [type(x) for x in (major, minor, patch)] == [int, int, int]


# ---------------------------------------------------------------- parse: errors


def test_parse_rejects_empty_string():
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse("")


@pytest.mark.parametrize("bad", [None, 123, 1.2, b"1.2.3", ["1", "2", "3"], (1, 2, 3)])
def test_parse_rejects_non_string(bad):
    with pytest.raises(ValueError, match="non-empty string"):
        semver.parse(bad)


@pytest.mark.parametrize("text", ["1.2.3+sha", "1.2.3-alpha+001", "+", "1.2.3+"])
def test_parse_rejects_build_metadata(text):
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse(text)


@pytest.mark.parametrize("text", ["1", "1.2", "1.2.3.4", "1.2.3.4.5", "-1.2.3", "1.2.3-"])
def test_parse_rejects_wrong_number_of_core_components(text):
    with pytest.raises(ValueError):
        semver.parse(text)


@pytest.mark.parametrize("text", ["1", "1.2", "1.2.3.4"])
def test_parse_wrong_component_count_message(text):
    with pytest.raises(ValueError, match="MAJOR.MINOR.PATCH"):
        semver.parse(text)


@pytest.mark.parametrize("text", ["a.2.3", "1.b.3", "1.2.c", "1..3", "1.2.", ".2.3",
                                  "1.2.-3", "1.2.3a", "1.2. 3", "x.y.z"])
def test_parse_rejects_non_numeric_components(text):
    with pytest.raises(ValueError):
        semver.parse(text)


def test_parse_non_numeric_message():
    with pytest.raises(ValueError, match="numeric"):
        semver.parse("1.2.x")


@pytest.mark.parametrize("text", ["01.2.3", "1.02.3", "1.2.03", "00.0.0", "1.2.000"])
def test_parse_rejects_leading_zeros(text):
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse(text)


def test_parse_rejects_empty_prerelease():
    with pytest.raises(ValueError, match="empty prerelease"):
        semver.parse("1.2.3-")


@pytest.mark.parametrize("text", ["1.2.3-.alpha", "1.2.3-alpha.", "1.2.3-a..b", "1.2.3-."])
def test_parse_rejects_empty_prerelease_identifier(text):
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse(text)


# ------------------------------------------------------------------- _pre_key


def test_pre_key_numeric():
    assert semver._pre_key("7") == (0, 7, "")


def test_pre_key_alphanumeric():
    assert semver._pre_key("alpha") == (1, 0, "alpha")


def test_pre_key_numeric_sorts_below_alphanumeric():
    assert semver._pre_key("999") < semver._pre_key("alpha")
    assert semver._pre_key("alpha") > semver._pre_key("0")


def test_pre_key_numeric_compares_numerically():
    assert semver._pre_key("2") < semver._pre_key("10")


def test_pre_key_alphanumeric_compares_lexically():
    assert semver._pre_key("alpha") < semver._pre_key("beta")
    assert semver._pre_key("rc") > semver._pre_key("beta")


def test_pre_key_equal_identifiers():
    assert semver._pre_key("alpha") == semver._pre_key("alpha")
    assert semver._pre_key("01") == semver._pre_key("1")


# -------------------------------------------------------------------- compare


def test_compare_identical():
    assert semver.compare("1.2.3", "1.2.3") == 0


def test_compare_identical_with_prerelease():
    assert semver.compare("1.2.3-alpha.1", "1.2.3-alpha.1") == 0


def test_compare_major():
    assert semver.compare("2.0.0", "1.9.9") == 1
    assert semver.compare("1.9.9", "2.0.0") == -1


def test_compare_minor():
    assert semver.compare("1.3.0", "1.2.9") == 1
    assert semver.compare("1.2.9", "1.3.0") == -1


def test_compare_patch():
    assert semver.compare("1.2.4", "1.2.3") == 1
    assert semver.compare("1.2.3", "1.2.4") == -1


def test_compare_core_numeric_not_lexicographic():
    assert semver.compare("10.0.0", "9.0.0") == 1
    assert semver.compare("1.10.0", "1.9.0") == 1
    assert semver.compare("1.0.10", "1.0.9") == 1


def test_compare_prerelease_sorts_below_release():
    assert semver.compare("1.0.0-alpha", "1.0.0") == -1
    assert semver.compare("1.0.0", "1.0.0-alpha") == 1


def test_compare_core_dominates_prerelease():
    assert semver.compare("1.0.1-alpha", "1.0.0") == 1
    assert semver.compare("1.0.0", "1.0.1-alpha") == -1


def test_compare_prerelease_alphanumeric_order():
    assert semver.compare("1.0.0-alpha", "1.0.0-beta") == -1
    assert semver.compare("1.0.0-beta", "1.0.0-alpha") == 1


def test_compare_prerelease_numeric_below_alphanumeric():
    assert semver.compare("1.0.0-1", "1.0.0-alpha") == -1
    assert semver.compare("1.0.0-alpha", "1.0.0-1") == 1


def test_compare_prerelease_numeric_identifiers_numerically():
    assert semver.compare("1.0.0-2", "1.0.0-10") == -1
    assert semver.compare("1.0.0-10", "1.0.0-2") == 1


def test_compare_prerelease_left_to_right():
    assert semver.compare("1.0.0-alpha.2", "1.0.0-beta.1") == -1
    assert semver.compare("1.0.0-alpha.1", "1.0.0-alpha.2") == -1
    assert semver.compare("1.0.0-alpha.2", "1.0.0-alpha.1") == 1


def test_compare_shorter_prerelease_below_longer():
    assert semver.compare("1.0.0-alpha", "1.0.0-alpha.1") == -1
    assert semver.compare("1.0.0-alpha.1", "1.0.0-alpha") == 1


def test_compare_equal_length_equal_prerelease_is_zero():
    assert semver.compare("1.0.0-a.b.c", "1.0.0-a.b.c") == 0


def test_compare_length_only_matters_after_equal_prefix():
    # differing first identifier decides even though left side is longer
    assert semver.compare("1.0.0-alpha.1.2", "1.0.0-beta") == -1


def test_compare_returns_only_minus_one_zero_one():
    pairs = [
        ("1.0.0", "1.0.0"),
        ("1.0.0", "2.0.0"),
        ("2.0.0", "1.0.0"),
        ("1.0.0-a", "1.0.0"),
        ("1.0.0", "1.0.0-a"),
        ("1.0.0-a", "1.0.0-b"),
        ("1.0.0-a", "1.0.0-a.1"),
    ]
    for a, b in pairs:
        result = semver.compare(a, b)
        assert result in (-1, 0, 1)
        assert isinstance(result, int)


def test_compare_antisymmetry():
    pairs = [
        ("1.0.0", "1.0.1"),
        ("1.0.0-alpha", "1.0.0-alpha.beta"),
        ("1.0.0-1", "1.0.0-a"),
        ("0.9.9", "1.0.0-0"),
    ]
    for a, b in pairs:
        assert semver.compare(a, b) == -semver.compare(b, a)


def test_compare_sorted_semver_chain():
    versions = [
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
    shuffled = list(reversed(versions))
    assert sorted(shuffled, key=functools.cmp_to_key(semver.compare)) == versions


def test_compare_propagates_parse_errors():
    with pytest.raises(ValueError):
        semver.compare("1.2", "1.2.3")
    with pytest.raises(ValueError):
        semver.compare("1.2.3", "1.2.3+build")