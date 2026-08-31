"""Tests for robots.py"""

import robots

import pytest


SPEC_VIOLATIONS = [
    "_match: docstring promises '*' means 'any run' plus a trailing '$' anchor, "
    "but a pattern ending in '*$' (e.g. '/private*$') ignores the final '*' and "
    "demands that the match end exactly at the end of the path, so "
    "'/private*$' fails to match '/private/data'.",
    "is_allowed: docstring says that when an allow and a disallow rule match "
    "with equal pattern length the allow wins, but the code uses a strict "
    "'>' comparison, so the rule that appears first in the list wins; a "
    "disallow listed before an equal-length allow incorrectly blocks the path.",
]


# ---------------------------------------------------------------------------
# _match: plain prefix patterns (no '*', no '$')
# ---------------------------------------------------------------------------

def test_match_exact_prefix():
    assert robots._match("/a", "/abc") is True


def test_match_full_path_equal_pattern():
    assert robots._match("/abc", "/abc") is True


def test_match_prefix_mismatch():
    assert robots._match("/b", "/abc") is False


def test_match_pattern_longer_than_path():
    assert robots._match("/abcd", "/abc") is False


def test_match_empty_pattern_matches_anything():
    assert robots._match("", "/whatever") is True
    assert robots._match("", "") is True


def test_match_prefix_is_not_substring_search():
    # patterns are anchored at the start of the path
    assert robots._match("fish", "/fish") is False


def test_match_is_case_sensitive():
    assert robots._match("/Fish", "/fish") is False
    assert robots._match("/fish", "/fish") is True


# ---------------------------------------------------------------------------
# _match: '*' wildcards (unanchored)
# ---------------------------------------------------------------------------

def test_match_star_in_middle():
    assert robots._match("/a*c", "/abc") is True
    assert robots._match("/a*c", "/aXYZc") is True


def test_match_star_matches_empty_run():
    assert robots._match("/a*c", "/ac") is True


def test_match_star_missing_tail():
    assert robots._match("/a*c", "/ab") is False


def test_match_trailing_star_matches_any_suffix():
    assert robots._match("/a*", "/abcdef") is True
    assert robots._match("/a*", "/a") is True


def test_match_leading_star():
    assert robots._match("*.gif", "/images/logo.gif") is True
    assert robots._match("*.gif", "/images/logo.png") is False


def test_match_leading_star_unanchored_allows_trailing_junk():
    assert robots._match("*.gif", "/logo.gif?size=2") is True


def test_match_only_star_matches_everything():
    assert robots._match("*", "/anything") is True
    assert robots._match("*", "") is True


def test_match_consecutive_stars_behave_like_one():
    assert robots._match("/a**c", "/abbbc") is True
    assert robots._match("/a**c", "/ac") is True


def test_match_multiple_stars_in_order():
    assert robots._match("/a*b*c", "/aXbYc") is True
    assert robots._match("/a*b*c", "/aXcYb") is False


def test_match_repeated_part_uses_leftmost_occurrence():
    assert robots._match("/a*a", "/aa") is True
    assert robots._match("/a*a*a", "/aaa") is True


def test_match_star_segments_must_not_overlap():
    # 'ab' can only be consumed once, so a second 'ab' is required
    assert robots._match("/ab*ab", "/abab") is True
    assert robots._match("/ab*ab", "/aba") is False


# ---------------------------------------------------------------------------
# _match: '$' anchor
# ---------------------------------------------------------------------------

def test_match_anchor_requires_exact_end():
    assert robots._match("/abc$", "/abc") is True
    assert robots._match("/abc$", "/abcd") is False


def test_match_anchor_with_star_extension_pattern():
    assert robots._match("/*.php$", "/index.php") is True
    assert robots._match("/*.php$", "/dir/index.php") is True


def test_match_anchor_rejects_query_string():
    assert robots._match("/*.php$", "/index.php?x=1") is False


def test_match_anchor_rejects_wrong_extension():
    assert robots._match("/*.php$", "/index.html") is False


def test_match_bare_anchor_matches_only_empty_path():
    assert robots._match("$", "") is True
    assert robots._match("$", "/") is False


def test_match_anchor_prefix_mismatch():
    assert robots._match("/a$", "/b") is False


def test_match_anchor_with_middle_star_and_exact_tail():
    assert robots._match("/a*b$", "/aXXb") is True
    assert robots._match("/a*b$", "/aXXbc") is False


# ---------------------------------------------------------------------------
# is_allowed: basics
# ---------------------------------------------------------------------------

def test_is_allowed_no_rules():
    assert robots.is_allowed([], "/anything") is True


def test_is_allowed_unmatched_path_is_allowed():
    rules = [("disallow", "/private")]
    assert robots.is_allowed(rules, "/public/index.html") is True


def test_is_allowed_matching_disallow_blocks():
    rules = [("disallow", "/private")]
    assert robots.is_allowed(rules, "/private/secret") is False


def test_is_allowed_matching_allow_permits():
    rules = [("allow", "/public")]
    assert robots.is_allowed(rules, "/public/page") is True


def test_is_allowed_disallow_root_blocks_everything_under_slash():
    rules = [("disallow", "/")]
    assert robots.is_allowed(rules, "/") is False
    assert robots.is_allowed(rules, "/x/y/z") is False


def test_is_allowed_disallow_root_does_not_match_empty_path():
    rules = [("disallow", "/")]
    assert robots.is_allowed(rules, "") is True


def test_is_allowed_star_disallow_blocks_everything():
    rules = [("disallow", "*")]
    assert robots.is_allowed(rules, "/whatever") is False


# ---------------------------------------------------------------------------
# is_allowed: empty patterns
# ---------------------------------------------------------------------------

def test_is_allowed_empty_disallow_matches_nothing():
    rules = [("disallow", "")]
    assert robots.is_allowed(rules, "/anything") is True
    assert robots.is_allowed(rules, "") is True


def test_is_allowed_empty_allow_matches_everything():
    rules = [("allow", "")]
    assert robots.is_allowed(rules, "/anything") is True


def test_is_allowed_empty_allow_loses_to_longer_disallow():
    rules = [("allow", ""), ("disallow", "/a")]
    assert robots.is_allowed(rules, "/a/b") is False


def test_is_allowed_empty_disallow_ignored_even_if_listed_first():
    rules = [("disallow", ""), ("allow", "/x")]
    assert robots.is_allowed(rules, "/x") is True


# ---------------------------------------------------------------------------
# is_allowed: longest-pattern-wins
# ---------------------------------------------------------------------------

def test_is_allowed_longer_allow_beats_shorter_disallow():
    rules = [("disallow", "/dir"), ("allow", "/dir/sub")]
    assert robots.is_allowed(rules, "/dir/sub/page") is True


def test_is_allowed_longer_disallow_beats_shorter_allow():
    rules = [("allow", "/dir"), ("disallow", "/dir/sub")]
    assert robots.is_allowed(rules, "/dir/sub/page") is False


def test_is_allowed_longest_wins_regardless_of_order():
    a = [("disallow", "/dir"), ("allow", "/dir/sub")]
    b = [("allow", "/dir/sub"), ("disallow", "/dir")]
    assert robots.is_allowed(a, "/dir/sub/x") is True
    assert robots.is_allowed(b, "/dir/sub/x") is True


def test_is_allowed_three_level_nesting():
    rules = [
        ("disallow", "/a"),
        ("allow", "/a/b"),
        ("disallow", "/a/b/c"),
    ]
    assert robots.is_allowed(rules, "/a/x") is False
    assert robots.is_allowed(rules, "/a/b/x") is True
    assert robots.is_allowed(rules, "/a/b/c/x") is False


def test_is_allowed_non_matching_long_rule_ignored():
    rules = [("disallow", "/short"), ("allow", "/a/very/long/other/path")]
    assert robots.is_allowed(rules, "/short/thing") is False


# ---------------------------------------------------------------------------
# is_allowed: tie-breaking (only the documented allow-first direction)
# ---------------------------------------------------------------------------

def test_is_allowed_equal_length_allow_listed_first_wins():
    rules = [("allow", "/x"), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/x/y") is True


def test_is_allowed_duplicate_identical_disallow_rules():
    rules = [("disallow", "/x"), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/x") is False


def test_is_allowed_duplicate_identical_allow_rules():
    rules = [("allow", "/x"), ("allow", "/x")]
    assert robots.is_allowed(rules, "/x") is True


# ---------------------------------------------------------------------------
# is_allowed: wildcards and anchors inside rules
# ---------------------------------------------------------------------------

def test_is_allowed_wildcard_disallow_with_anchored_allow_exception():
    rules = [("disallow", "/*.php"), ("allow", "/index.php$")]
    assert robots.is_allowed(rules, "/index.php") is True
    assert robots.is_allowed(rules, "/other.php") is False


def test_is_allowed_anchored_disallow_only_blocks_exact_end():
    rules = [("disallow", "/*.php$")]
    assert robots.is_allowed(rules, "/a.php") is False
    assert robots.is_allowed(rules, "/a.php?x=1") is True


def test_is_allowed_anchor_counts_toward_pattern_length():
    # '/a$' (len 3) is longer than '/a' (len 2), so it wins on '/a'
    rules = [("disallow", "/a"), ("allow", "/a$")]
    assert robots.is_allowed(rules, "/a") is True
    assert robots.is_allowed(rules, "/a/b") is False


def test_is_allowed_wildcard_in_the_middle():
    rules = [("disallow", "/dir/*/private")]
    assert robots.is_allowed(rules, "/dir/x/private/f") is False
    assert robots.is_allowed(rules, "/dir/x/public/f") is True


def test_is_allowed_case_sensitive_rules():
    rules = [("disallow", "/Private")]
    assert robots.is_allowed(rules, "/private") is True
    assert robots.is_allowed(rules, "/Private") is False


def test_is_allowed_accepts_any_iterable_of_pairs():
    rules = (("disallow", "/a"),)
    assert robots.is_allowed(rules, "/a") is False
    assert robots.is_allowed(iter([("disallow", "/a")]), "/a") is False


def test_is_allowed_returns_bool():
    assert isinstance(robots.is_allowed([("disallow", "/a")], "/a"), bool)
    assert isinstance(robots.is_allowed([], "/a"), bool)