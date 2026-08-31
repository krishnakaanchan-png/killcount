import robots

SPEC_VIOLATIONS = [
    "is_allowed: docstring says an allow rule wins over a disallow rule of equal "
    "pattern length, but the code keeps the first rule seen for a given length "
    "(strict '>'), so [('disallow','/a'), ('allow','/a')] disallows '/a'.",
    "_match: a pattern ending in '*$' (e.g. '/a*$') should match any path "
    "starting with '/a', but the code requires the match position to equal "
    "len(path), so only '/a' itself matches.",
]


# --- _match: literal patterns -------------------------------------------------

def test_match_literal_prefix():
    assert robots._match("/foo", "/foo/bar") is True


def test_match_literal_exact():
    assert robots._match("/foo", "/foo") is True


def test_match_literal_mismatch():
    assert robots._match("/foo", "/bar") is False


def test_match_empty_pattern_matches_everything():
    assert robots._match("", "/anything") is True


def test_match_pattern_longer_than_path():
    assert robots._match("/foobar", "/foo") is False


# --- _match: wildcards -------------------------------------------------------

def test_match_star_only():
    assert robots._match("*", "/x/y") is True


def test_match_star_in_middle():
    assert robots._match("/a*b", "/aXb") is True


def test_match_star_in_middle_no_tail():
    assert robots._match("/a*b", "/aXc") is False


def test_match_star_tail_may_be_followed_by_more():
    assert robots._match("/a*b", "/aXbZ") is True


def test_match_part_searched_after_prefix_only():
    # 'a' after position 2 does not exist in "/ab", so this must not match.
    assert robots._match("/a*a", "/ab") is False


def test_match_part_searched_after_prefix_positive():
    assert robots._match("/a*a", "/aba") is True


def test_match_search_resumes_after_previous_part():
    # The second "bb" must be found strictly after the first one ends.
    assert robots._match("/a*bb*bb", "/axbbb") is False
    assert robots._match("/a*bb*bb", "/axbbbb") is True


def test_match_consecutive_stars():
    assert robots._match("/a**b", "/aXXb") is True
    assert robots._match("/a**b", "/aXXc") is False


def test_match_every_nonempty_part_is_required():
    # Each literal between stars must be present, including single characters.
    assert robots._match("/a*x*b", "/ayb") is False
    assert robots._match("/a*x*b", "/axyb") is True
    assert robots._match("/a*y*b", "/axb") is False


def test_match_prefix_must_be_at_start():
    assert robots._match("b*c", "abc") is False


def test_match_trailing_star_unanchored():
    assert robots._match("/a*", "/abc") is True
    assert robots._match("/a*", "/bbc") is False


# --- _match: '$' anchor ------------------------------------------------------

def test_match_anchor_exact():
    assert robots._match("/foo$", "/foo") is True


def test_match_anchor_rejects_longer_path():
    assert robots._match("/foo$", "/foobar") is False


def test_match_anchor_rejects_shorter_path():
    assert robots._match("/foo$", "/fo") is False


def test_match_anchor_with_wildcard():
    assert robots._match("/a*b$", "/aXXb") is True


def test_match_anchor_with_wildcard_not_at_end():
    assert robots._match("/a*b$", "/aXXbc") is False


def test_match_anchor_with_wildcard_missing_tail():
    assert robots._match("/a*b$", "/aXXc") is False


def test_match_anchor_only_pattern():
    assert robots._match("$", "") is True
    assert robots._match("$", "/x") is False


def test_match_dollar_not_at_end_is_literal():
    assert robots._match("/a$b", "/a$b/c") is True
    assert robots._match("/a$b", "/ab") is False


# --- is_allowed --------------------------------------------------------------

def test_allowed_no_rules():
    assert robots.is_allowed([], "/anything") is True


def test_allowed_when_no_rule_matches():
    assert robots.is_allowed([("disallow", "/private")], "/public") is True


def test_disallowed_by_matching_rule():
    assert robots.is_allowed([("disallow", "/private")], "/private/x") is False


def test_disallow_root_blocks_everything():
    assert robots.is_allowed([("disallow", "/")], "/anything") is False


def test_allow_rule_alone_allows():
    assert robots.is_allowed([("allow", "/pub")], "/pub/x") is True


def test_rules_after_a_non_matching_rule_are_still_considered():
    rules = [("disallow", "/zzz"), ("disallow", "/a")]
    assert robots.is_allowed(rules, "/a/b") is False


def test_matching_allow_after_non_matching_rules():
    rules = [("disallow", "/nope"), ("allow", "/a"), ("disallow", "/")]
    assert robots.is_allowed(rules, "/a/b") is True


def test_longer_allow_beats_shorter_disallow():
    rules = [("disallow", "/a"), ("allow", "/a/b")]
    assert robots.is_allowed(rules, "/a/b/c") is True


def test_longer_disallow_beats_shorter_allow():
    rules = [("allow", "/a"), ("disallow", "/a/b")]
    assert robots.is_allowed(rules, "/a/b/c") is False


def test_longer_disallow_listed_first_still_wins():
    rules = [("disallow", "/a/b"), ("allow", "/a")]
    assert robots.is_allowed(rules, "/a/b/c") is False


def test_equal_length_allow_first_wins():
    rules = [("allow", "/a"), ("disallow", "/a")]
    assert robots.is_allowed(rules, "/a/b") is True


def test_empty_disallow_matches_nothing():
    assert robots.is_allowed([("disallow", "")], "/anything") is True


def test_empty_disallow_does_not_shadow_real_disallow():
    rules = [("disallow", ""), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/x/y") is False


def test_empty_allow_allows():
    assert robots.is_allowed([("allow", "")], "/anything") is True


def test_wildcard_rules_are_matched():
    rules = [("disallow", "/*.pdf$")]
    assert robots.is_allowed(rules, "/docs/a.pdf") is False
    assert robots.is_allowed(rules, "/docs/a.pdf.html") is True


def test_non_matching_disallow_ignored_in_favour_of_default():
    rules = [("disallow", "/a/b/c/d"), ("disallow", "/z")]
    assert robots.is_allowed(rules, "/a/b") is True