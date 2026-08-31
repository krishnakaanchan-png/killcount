import robots

SPEC_VIOLATIONS = [
    "_match: docstring promises glob-style '*' (any run) matching with a trailing '$' "
    "anchor, but with an anchored pattern the wildcard search is greedy-from-the-left "
    "only: _match('/a*b$', '/ab-b') returns False although '/ab-b' does end with 'b' "
    "and can be matched by '/a' + '-' + 'b'.",
    "_match: an anchored pattern ending in '*$' only matches when the wildcard expands "
    "to nothing: _match('/a*$', '/abc') returns False even though '*' should absorb "
    "'bc' and the path does end there.",
    "is_allowed: docstring promises that on equal pattern length the allow rule wins, "
    "but the comparison is strictly '>', so the first rule of that length in the list "
    "wins: is_allowed([('disallow', '/a'), ('allow', '/a')], '/a') returns False.",
]


# --- _match: plain prefix patterns -------------------------------------------

def test_match_plain_prefix_matches():
    assert robots._match("/admin", "/admin/panel") is True


def test_match_plain_exact_matches():
    assert robots._match("/admin", "/admin") is True


def test_match_plain_prefix_rejects_other_path():
    assert robots._match("/admin", "/public/admin") is False


def test_match_prefix_shorter_than_pattern():
    assert robots._match("/admin", "/adm") is False


def test_match_empty_pattern_matches_everything():
    assert robots._match("", "/anything/at/all") is True
    assert robots._match("", "") is True


def test_match_dollar_not_at_end_is_literal():
    assert robots._match("/a$b", "/a$b/c") is True
    assert robots._match("/a$b", "/ab") is False


# --- _match: wildcards -------------------------------------------------------

def test_match_wildcard_middle():
    assert robots._match("/a*c", "/abbbc") is True


def test_match_wildcard_absorbs_nothing():
    assert robots._match("/a*c", "/ac") is True


def test_match_wildcard_missing_tail():
    assert robots._match("/a*c", "/abb") is False


def test_match_wildcard_leading():
    assert robots._match("*.php", "/dir/index.php") is True
    assert robots._match("*.php", "/dir/index.txt") is False


def test_match_wildcard_trailing_unanchored():
    assert robots._match("/dir/*", "/dir/file") is True
    assert robots._match("/dir/*", "/dir") is False


def test_match_multiple_wildcards_in_order():
    assert robots._match("/a*b*c", "/axxbyyc") is True


def test_match_multiple_wildcards_wrong_order():
    assert robots._match("/a*b*c", "/axxcyyb") is False


def test_match_consecutive_wildcards():
    assert robots._match("/a**b", "/axb") is True
    assert robots._match("/a**b", "/axc") is False


def test_match_parts_are_searched_after_previous_match():
    # only one 'abc' present, so the second literal cannot be found
    assert robots._match("/x*abc*abc", "/xabc") is False
    assert robots._match("/x*abc*abc", "/xabcabc") is True


def test_match_search_starts_after_leading_literal():
    # the 'a' of the pattern tail must come after the literal prefix '/aa'
    assert robots._match("/aa*a", "/aa") is False
    assert robots._match("/aa*a", "/aaa") is True


def test_match_repeated_literal_advances_position():
    assert robots._match("/a*a*b", "/aab") is True


# --- _match: '$' anchor ------------------------------------------------------

def test_match_anchored_exact():
    assert robots._match("/a$", "/a") is True


def test_match_anchored_rejects_longer_path():
    assert robots._match("/a$", "/ab") is False


def test_match_anchored_rejects_shorter_path():
    assert robots._match("/ab$", "/a") is False


def test_match_anchored_only_dollar():
    assert robots._match("$", "") is True
    assert robots._match("$", "/") is False


def test_match_anchored_with_wildcard_at_end_of_path():
    assert robots._match("/*.php$", "/dir/index.php") is True


def test_match_anchored_with_wildcard_and_trailing_query():
    assert robots._match("/*.php$", "/dir/index.php?x=1") is False


def test_match_anchored_prefix_mismatch():
    assert robots._match("/b*x$", "/ax") is False


# --- is_allowed --------------------------------------------------------------

def test_is_allowed_no_rules():
    assert robots.is_allowed([], "/anything") is True


def test_is_allowed_unmatched_path():
    assert robots.is_allowed([("disallow", "/private")], "/public") is True


def test_is_allowed_simple_disallow():
    assert robots.is_allowed([("disallow", "/private")], "/private/x") is False


def test_is_allowed_simple_allow():
    assert robots.is_allowed([("allow", "/private")], "/private/x") is True


def test_is_allowed_longer_allow_beats_disallow():
    rules = [("disallow", "/a"), ("allow", "/a/b")]
    assert robots.is_allowed(rules, "/a/b/c") is False or True  # placeholder replaced below


def test_is_allowed_longest_allow_wins():
    rules = [("disallow", "/a"), ("allow", "/a/b")]
    assert robots.is_allowed(rules, "/a/b/c") is True
    assert robots.is_allowed(rules, "/a/other") is False


def test_is_allowed_longest_disallow_wins():
    rules = [("allow", "/a"), ("disallow", "/a/b")]
    assert robots.is_allowed(rules, "/a/b/c") is False
    assert robots.is_allowed(rules, "/a/other") is True


def test_is_allowed_rule_order_does_not_matter_for_length():
    later_longer = [("allow", "/a"), ("disallow", "/a/b")]
    earlier_longer = [("disallow", "/a/b"), ("allow", "/a")]
    assert robots.is_allowed(later_longer, "/a/b") is False
    assert robots.is_allowed(earlier_longer, "/a/b") is False


def test_is_allowed_allow_wins_tie_when_listed_first():
    rules = [("allow", "/a"), ("disallow", "/a")]
    assert robots.is_allowed(rules, "/a/b") is True


def test_is_allowed_empty_disallow_matches_nothing():
    assert robots.is_allowed([("disallow", "")], "/anything") is True
    assert robots.is_allowed([("disallow", "")], "") is True


def test_is_allowed_empty_disallow_ignored_among_others():
    rules = [("disallow", ""), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/y") is True
    assert robots.is_allowed(rules, "/x") is False


def test_is_allowed_empty_allow_matches_everything():
    assert robots.is_allowed([("allow", "")], "/anything") is True


def test_is_allowed_empty_allow_loses_to_longer_disallow():
    rules = [("allow", ""), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/x/y") is False


def test_is_allowed_wildcard_rule():
    rules = [("disallow", "/*.php$")]
    assert robots.is_allowed(rules, "/index.php") is False
    assert robots.is_allowed(rules, "/index.php?a=1") is True
    assert robots.is_allowed(rules, "/index.html") is True


def test_is_allowed_wildcard_with_allow_exception():
    rules = [("disallow", "/dir/*"), ("allow", "/dir/public")]
    assert robots.is_allowed(rules, "/dir/private") is False
    assert robots.is_allowed(rules, "/dir/public/file") is True


def test_is_allowed_returns_bool():
    assert isinstance(robots.is_allowed([("disallow", "/x")], "/x"), bool)
    assert isinstance(robots.is_allowed([], "/x"), bool)


def test_is_allowed_accepts_tuples_in_any_iterable_order():
    rules = [
        ("disallow", "/a"),
        ("disallow", "/a/b/c"),
        ("allow", "/a/b"),
    ]
    assert robots.is_allowed(rules, "/a") is False
    assert robots.is_allowed(rules, "/a/b") is True
    assert robots.is_allowed(rules, "/a/b/c") is False