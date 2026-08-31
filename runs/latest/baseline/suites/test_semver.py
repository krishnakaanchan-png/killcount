"""Tests for the `semver` module."""

import functools

import pytest

import semver


SPEC_VIOLATIONS = []


# ---------------------------------------------------------------- parse: ok

@pytest.mark.parametrize(
    "text,expected",
    [
        ("0.0.0", (0, 0, 0, ())),
        ("1.2.3", (1, 2, 3, ())),
        ("10.20.30", (10, 20, 30, ())),
        ("1.0.0", (1, 0, 0, ())),
        ("0.1.0", (0, 1, 0, ())),
        ("123456789.0.1", (123456789, 0, 1, ())),
    ],
)
def test_parse_core_versions(text, expected):
    assert semver.parse(text) == expected


def test_parse_returns_four_tuple_with_expected_types():
    result = semver.parse("1.2.3-alpha.1")
    assert isinstance(result, tuple)
    assert len(result) == 4
    assert all(isinstance(n, int) for n in result[:3])
    assert isinstance(result[3], tuple)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1.0.0-alpha", (1, 0, 0, ("alpha",))),
        ("1.0.0-alpha.1", (1, 0, 0, ("alpha", "1"))),
        ("1.0.0-0.3.7", (1, 0, 0, ("0", "3", "7"))),
        ("1.0.0-x.7.z.92", (1, 0, 0, ("x", "7", "z", "92"))),
        ("2.3.4-rc", (2, 3, 4, ("rc",))),
        ("1.0.0-0", (1, 0, 0, ("0",))),
    ],
)
def test_parse_prerelease(text, expected):
    assert semver.parse(text) == expected


def test_parse_prerelease_identifiers_are_strings():
    _, _, _, pre = semver.parse("1.0.0-1.2.3")
    assert pre == ("1", "2", "3")
    assert all(isinstance(i, str) for i in pre)


def test_parse_splits_on_first_hyphen_only():
    # Only the first hyphen separates core from prerelease; the rest belongs
    # to the (single) prerelease identifier.
    assert semver.parse("1.0.0-alpha-beta") == (1, 0, 0, ("alpha-beta",))


def test_parse_empty_prerelease_tuple_for_plain_version():
    assert semver.parse("1.2.3")[3] == ()


# ------------------------------------------------------------- parse: errors

@pytest.mark.parametrize("bad", [None, 1, 1.5, b"1.2.3", ["1.2.3"], (), True])
def test_parse_rejects_non_strings(bad):
    with pytest.raises(ValueError):
        semver.parse(bad)


def test_parse_rejects_empty_string():
    with pytest.raises(ValueError, match="non-empty"):
        semver.parse("")


@pytest.mark.parametrize(
    "bad",
    ["1.2.3+sha", "1.2.3-alpha+001", "+", "1.0.0+20130313144700"],
)
def test_parse_rejects_build_metadata(bad):
    with pytest.raises(ValueError, match="build metadata"):
        semver.parse(bad)


@pytest.mark.parametrize("bad", ["1", "1.2", "1.2.3.4", "....", "1.2.3.4-a", "-"])
def test_parse_rejects_wrong_component_count(bad):
    with pytest.raises(ValueError):
        semver.parse(bad)


@pytest.mark.parametrize(
    "bad",
    ["a.b.c", "1.2.x", "1..3", "..", "1.-2.3", "1.2.-3", " 1.2.3", "1.2.3 ", "1.2. 3"],
)
def test_parse_rejects_non_numeric_components(bad):
    with pytest.raises(ValueError):
        semver.parse(bad)


@pytest.mark.parametrize("bad", ["01.2.3", "1.02.3", "1.2.03", "00.0.0", "1.2.007"])
def test_parse_rejects_leading_zeros(bad):
    with pytest.raises(ValueError, match="leading zeros"):
        semver.parse(bad)


def test_parse_allows_single_zero_components():
    assert semver.parse("0.0.0") == (0, 0, 0, ())


def test_parse_rejects_empty_prerelease():
    with pytest.raises(ValueError, match="empty prerelease"):
        semver.parse("1.2.3-")


@pytest.mark.parametrize("bad", ["1.2.3-alpha..1", "1.2.3-.alpha", "1.2.3-alpha."])
def test_parse_rejects_empty_prerelease_identifier(bad):
    with pytest.raises(ValueError, match="empty prerelease identifier"):
        semver.parse(bad)


def test_parse_error_is_valueerror_subclass_only():
    with pytest.raises(ValueError) as exc:
        semver.parse("nope")
    assert type(exc.value) is ValueError


# ------------------------------------------------------------------ _pre_key

def test_pre_key_numeric_sorts_below_alphanumeric():
    assert semver._pre_key("999") < semver._pre_key("a")
    assert semver._pre_key("0") < semver._pre_key("A")


def test_pre_key_numeric_compares_by_value_not_lexicographically():
    assert semver._pre_key("2") < semver._pre_key("11")


def test_pre_key_alphanumeric_compares_lexicographically():
    assert semver._pre_key("alpha") < semver._pre_key("beta")
    assert semver._pre_key("rc") > semver._pre_key("beta")


def test_pre_key_equal_for_identical_identifiers():
    assert semver._pre_key("alpha") == semver._pre_key("alpha")
    assert semver._pre_key("7") == semver._pre_key("7")


# ---------------------------------------------------------------- compare: =

@pytest.mark.parametrize(
    "text",
    ["0.0.0", "1.2.3", "1.0.0-alpha", "1.0.0-alpha.1", "9.9.9-x.7.z.92"],
)
def test_compare_equal_versions(text):
    assert semver.compare(text, text) == 0


def test_compare_returns_int_in_range():
    for a, b in [("1.0.0", "1.0.0"), ("1.0.0", "2.0.0"), ("2.0.0", "1.0.0")]:
        result = semver.compare(a, b)
        assert isinstance(result, int)
        assert result in (-1, 0, 1)


# -------------------------------------------------------- compare: core parts

@pytest.mark.parametrize(
    "lower,higher",
    [
        ("1.0.0", "2.0.0"),
        ("2.0.0", "2.1.0"),
        ("2.1.0", "2.1.1"),
        ("0.0.1", "0.1.0"),
        ("0.9.9", "1.0.0"),
        ("1.2.3", "10.0.0"),
        ("1.2.9", "1.10.0"),
    ],
)
def test_compare_core_ordering(lower, higher):
    assert semver.compare(lower, higher) == -1
    assert semver.compare(higher, lower) == 1


def test_compare_major_dominates_minor_and_patch():
    assert semver.compare("1.99.99", "2.0.0") == -1


def test_compare_minor_dominates_patch():
    assert semver.compare("1.1.0", "1.0.99") == 1


# -------------------------------------------------- compare: prerelease rules

@pytest.mark.parametrize(
    "pre,release",
    [
        ("1.0.0-alpha", "1.0.0"),
        ("1.0.0-rc.1", "1.0.0"),
        ("0.0.1-0", "0.0.1"),
    ],
)
def test_prerelease_sorts_below_release(pre, release):
    assert semver.compare(pre, release) == -1
    assert semver.compare(release, pre) == 1


def test_prerelease_does_not_affect_different_core_versions():
    assert semver.compare("1.0.0", "1.0.1-alpha") == -1
    assert semver.compare("2.0.0-alpha", "1.9.9") == 1


@pytest.mark.parametrize(
    "lower,higher",
    [
        ("1.0.0-alpha", "1.0.0-alpha.1"),
        ("1.0.0-alpha.1", "1.0.0-alpha.beta"),
        ("1.0.0-alpha.beta", "1.0.0-beta"),
        ("1.0.0-beta", "1.0.0-beta.2"),
        ("1.0.0-beta.2", "1.0.0-beta.11"),
        ("1.0.0-beta.11", "1.0.0-rc.1"),
    ],
)
def test_prerelease_ordering_spec_chain(lower, higher):
    assert semver.compare(lower, higher) == -1
    assert semver.compare(higher, lower) == 1


def test_numeric_prerelease_identifier_sorts_below_alphanumeric():
    assert semver.compare("1.0.0-1", "1.0.0-alpha") == -1
    assert semver.compare("1.0.0-alpha", "1.0.0-1") == 1


def test_numeric_prerelease_identifiers_compare_numerically():
    assert semver.compare("1.0.0-2", "1.0.0-11") == -1
    assert semver.compare("1.0.0-11", "1.0.0-2") == 1


def test_shorter_prerelease_sorts_below_longer_when_prefix_equal():
    assert semver.compare("1.0.0-alpha", "1.0.0-alpha.0") == -1
    assert semver.compare("1.0.0-alpha.0", "1.0.0-alpha") == 1
    assert semver.compare("1.0.0-a.b", "1.0.0-a.b.c") == -1


def test_length_only_matters_when_all_common_identifiers_equal():
    # The differing first identifier wins over the length rule.
    assert semver.compare("1.0.0-beta.1.2.3", "1.0.0-rc") == -1


def test_equal_length_equal_identifiers_is_zero():
    assert semver.compare("1.0.0-a.1.b", "1.0.0-a.1.b") == 0


# ------------------------------------------------------ compare: general laws

PAIRS = [
    ("1.0.0", "1.0.0"),
    ("1.0.0", "1.0.1"),
    ("1.0.0-alpha", "1.0.0"),
    ("1.0.0-alpha", "1.0.0-alpha.1"),
    ("2.0.0-rc.1", "1.9.9"),
    ("1.0.0-1", "1.0.0-alpha"),
]


@pytest.mark.parametrize("a,b", PAIRS)
def test_compare_is_antisymmetric(a, b):
    assert semver.compare(a, b) == -semver.compare(b, a)


SORTED_CHAIN = [
    "0.0.1",
    "0.1.0",
    "1.0.0-0",
    "1.0.0-1",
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


def test_chain_is_strictly_increasing():
    for lower, higher in zip(SORTED_CHAIN, SORTED_CHAIN[1:]):
        assert semver.compare(lower, higher) == -1, (lower, higher)


def test_chain_is_transitively_consistent():
    for i, a in enumerate(SORTED_CHAIN):
        for j, b in enumerate(SORTED_CHAIN):
            expected = 0 if i == j else (-1 if i < j else 1)
            assert semver.compare(a, b) == expected, (a, b)


def test_sorting_with_cmp_to_key_reproduces_chain():
    shuffled = list(reversed(SORTED_CHAIN))
    result = sorted(shuffled, key=functools.cmp_to_key(semver.compare))
    assert result == SORTED_CHAIN


# ------------------------------------------------- compare: error propagation

@pytest.mark.parametrize(
    "a,b",
    [
        ("1.0", "1.0.0"),
        ("1.0.0", "1.0"),
        ("1.0.0+build", "1.0.0"),
        ("1.0.0", None),
        (None, "1.0.0"),
        ("", ""),
        ("1.0.0-", "1.0.0"),
        ("01.0.0", "1.0.0"),
    ],
)
def test_compare_propagates_parse_errors(a, b):
    with pytest.raises(ValueError):
        semver.compare(a, b)