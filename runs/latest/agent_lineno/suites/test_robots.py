import pytest

import robots

SPEC_VIOLATIONS = [
    "is_allowed: the docstring says that when an allow and a disallow rule match with "
    "equal pattern length the allow wins, but the code uses a strict '>' comparison, so "
    "the rule that appears first in the list wins; a disallow listed before an "
    "equal-length allow beats it.",
    "_match: '*' is matched non-backtracking with str.find, so glob-style anchored "
    "patterns can fail: '/a*$' does not match '/abc' and '/a*b$' does not match "
    "'/axbyb', even though '*' should mean 'any run'.",
]


# ---------------------------------------------------------------- _match: prefixes

def test_match_plain_prefix_true():
    assert robots._match("/a", "/abc") is True


def test_match_plain_prefix_false():
    assert robots._match("/b", "/abc") is False


def test_match_empty_pattern_matches_everything():
    assert robots._match("", "/anything") is True
    assert robots._match("", "") is True


def test_match_pattern_longer_than_path():
    assert robots._match("/abc", "/ab") is False


def test_match_unanchored_pattern_ignores_the_tail():
    # would be False if the implementation treated every pattern as anchored
    assert robots._match("/a", "/abcdef") is True


# ---------------------------------------------------------------- _match: stars

def test_match_star_in_middle():
    assert robots._match("/a*c", "/abc") is True
    assert robots._match("/a*c", "/abd") is False


def test_match_star_matches_empty_run():
    assert robots._match("/a*c", "/ac") is True


def test_match_trailing_star():
    assert robots._match("/a*", "/abc") is True
    assert robots._match("/a*", "/b") is False


def test_match_leading_star():
    assert robots._match("*x", "/ax") is True
    assert robots._match("*x", "/ab") is False


def test_match_consecutive_stars_behave_as_one():
    assert robots._match("/a**b", "/aXYb") is True
    assert robots._match("/a**b", "/aXY") is False


def test_match_part_after_star_is_searched_only_after_the_prefix():
    # 'a' occurs at index 1 but only positions >= 2 may be used
    assert robots._match("/a*a", "/ab") is False
    assert robots._match("/a*a", "/aba") is True


def test_match_second_part_searched_after_first_part_ends():
    # 'ab' occurs once, so the second 'ab' cannot be found after it
    assert robots._match("/x*ab*ab", "/xab") is False
    assert robots._match("/x*ab*ab", "/xabab") is True


def test_match_search_position_advances_past_whole_part():
    # if pos were set to the start of the found part instead of its end,
    # the trailing 'b' would be found again inside 'bb'
    assert robots._match("/a*bb*b", "/abb") is False
    assert robots._match("/a*bb*b", "/abbxb") is True


def test_match_all_stars_are_split_not_just_the_first():
    assert robots._match("/a*b*c", "/aXbYcZ") is True
    assert robots._match("/a*b*c", "/aXcYb") is False


def test_match_pattern_that_is_only_a_star():
    assert robots._match("*", "/whatever") is True


# ---------------------------------------------------------------- _match: '$' anchor

def test_match_anchored_exact():
    assert robots._match("/abc$", "/abc") is True


def test_match_anchored_rejects_longer_path():
    assert robots._match("/abc$", "/abcd") is False


def test_match_anchored_rejects_shorter_path():
    assert robots._match("/abc$", "/ab") is False


def test_match_anchored_with_star():
    assert robots._match("/a*b$", "/aXYb") is True
    assert robots._match("/a*b$", "/aXYbZ") is False


def test_match_anchored_with_two_stars_checks_the_last_literal():
    assert robots._match("/a*b*c$", "/aXbYc") is True
    assert robots._match("/a*b*c$", "/aXbYcZ") is False
    assert robots._match("/a*b*c$", "/aXbY") is False


def test_match_anchored_dollar_only():
    assert robots._match("$", "") is True
    assert robots._match("$", "/") is False


def test_match_dollar_in_the_middle_is_literal():
    assert robots._match("/a$b", "/a$bc") is True
    assert robots._match("/a$b", "/ab") is False


def test_match_anchored_star_at_end_with_exact_prefix():
    assert robots._match("/a*$", "/a") is True


# ---------------------------------------------------------------- is_allowed

def test_is_allowed_no_rules():
    assert robots.is_allowed([], "/x") is True


def test_is_allowed_no_matching_rule():
    assert robots.is_allowed([("disallow", "/private")], "/public") is True


def test_is_allowed_matching_disallow():
    assert robots.is_allowed([("disallow", "/private")], "/private/x") is False


def test_is_allowed_matching_allow():
    assert robots.is_allowed([("allow", "/pub")], "/pub/x") is True


def test_is_allowed_longer_allow_beats_shorter_disallow():
    rules = [("disallow", "/a"), ("allow", "/ab")]
    assert robots.is_allowed(rules, "/abc") is True


def test_is_allowed_longer_disallow_beats_shorter_allow():
    rules = [("allow", "/a"), ("disallow", "/ab")]
    assert robots.is_allowed(rules, "/abc") is False


def test_is_allowed_longer_disallow_beats_shorter_allow_reordered():
    rules = [("disallow", "/ab"), ("allow", "/a")]
    assert robots.is_allowed(rules, "/abc") is False


def test_is_allowed_equal_length_allow_listed_first_wins():
    rules = [("allow", "/a"), ("disallow", "/a")]
    assert robots.is_allowed(rules, "/abc") is True


def test_is_allowed_skips_non_matching_rules_and_keeps_scanning():
    # a leading non-matching rule must not abort the scan
    assert robots.is_allowed([("allow", "/x"), ("disallow", "/a/b")], "/a/b/c") is False
    assert robots.is_allowed([("disallow", "/x"), ("allow", "/a/b")], "/a/b/c") is True


def test_is_allowed_non_matching_rule_never_wins():
    # a long non-matching pattern must not be recorded as the best rule
    assert robots.is_allowed([("disallow", "/very/long/other")], "/a") is True


def test_is_allowed_single_character_pattern_counts():
    assert robots.is_allowed([("disallow", "/")], "/x") is False


def test_is_allowed_zero_length_pattern_of_non_disallow_kind_counts():
    # the empty-pattern exemption only applies to "disallow", and a zero-length
    # pattern still beats "no rule matched at all"
    assert robots.is_allowed([("deny", "")], "/x") is False


def test_is_allowed_empty_disallow_matches_nothing():
    assert robots.is_allowed([("disallow", "")], "/x") is True
    assert robots.is_allowed([("disallow", "")], "") is True


def test_is_allowed_empty_disallow_does_not_suppress_other_disallows():
    rules = [("disallow", ""), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/x") is False


def test_is_allowed_empty_allow_pattern_matches_and_allows():
    assert robots.is_allowed([("allow", "")], "/x") is True


def test_is_allowed_empty_allow_is_shorter_than_any_disallow():
    rules = [("allow", ""), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/x") is False


def test_is_allowed_uses_pattern_matching_with_stars():
    rules = [("disallow", "/*.php")]
    assert robots.is_allowed(rules, "/dir/index.php") is False
    assert robots.is_allowed(rules, "/dir/index.html") is True


def test_is_allowed_uses_anchored_patterns():
    rules = [("disallow", "/x$")]
    assert robots.is_allowed(rules, "/x") is False
    assert robots.is_allowed(rules, "/xy") is True


def test_is_allowed_unknown_kind_never_allows_like_allow():
    # only the exact string "allow" grants access
    rules = [("deny", "/x")]
    assert robots.is_allowed(rules, "/x") is False


def test_is_allowed_many_rules_longest_wins():
    rules = [
        ("allow", "/a"),
        ("disallow", "/a/b"),
        ("allow", "/a/b/c"),
        ("disallow", "/z"),
    ]
    assert robots.is_allowed(rules, "/a/b/c/d") is True
    assert robots.is_allowed(rules, "/a/b/x") is False
    assert robots.is_allowed(rules, "/a/x") is True