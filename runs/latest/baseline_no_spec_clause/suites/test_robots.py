import pytest

import robots


# ---------------------------------------------------------------------------
# _match: plain prefix behaviour (no wildcards, no anchor)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern,path",
    [
        ("/private", "/private"),
        ("/private", "/private/"),
        ("/private", "/private/page.html"),
        ("/private", "/privatestuff"),
        ("/", "/"),
        ("/", "/anything/at/all"),
        ("/a", "/a"),
    ],
)
def test_match_prefix_true(pattern, path):
    assert robots._match(pattern, path) is True


@pytest.mark.parametrize(
    "pattern,path",
    [
        ("/private", "/public"),
        ("/private", "/priv"),
        ("/private", ""),
        ("/private", "private"),
        ("/a/b", "/a/c"),
        ("/", ""),
    ],
)
def test_match_prefix_false(pattern, path):
    assert robots._match(pattern, path) is False


def test_match_is_case_sensitive():
    assert robots._match("/Foo", "/Foo") is True
    assert robots._match("/Foo", "/foo") is False


def test_match_empty_pattern_matches_everything():
    assert robots._match("", "") is True
    assert robots._match("", "/") is True
    assert robots._match("", "/deep/path?q=1") is True


def test_match_treats_regex_metacharacters_literally():
    assert robots._match("/a.b", "/a.b") is True
    assert robots._match("/a.b", "/axb") is False
    assert robots._match("/a+b", "/a+b") is True
    assert robots._match("/a+b", "/ab") is False
    assert robots._match("/q?x", "/q?x=1") is True
    assert robots._match("/q?x", "/qx") is False


def test_match_literal_dollar_not_at_end_is_not_an_anchor():
    assert robots._match("/a$b", "/a$b") is True
    assert robots._match("/a$b", "/a$bc") is True
    assert robots._match("/a$b", "/ab") is False


# ---------------------------------------------------------------------------
# _match: '*' wildcards
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern,path",
    [
        ("*", ""),
        ("*", "/anything"),
        ("/*", "/"),
        ("/*", "/foo/bar"),
        ("/a*b", "/ab"),
        ("/a*b", "/axxxb"),
        ("/a*b", "/axxxbyyy"),
        ("*.gif", "/images/logo.gif"),
        ("*.gif", ".gif"),
        ("/x*y*z", "/x1y2z"),
        ("/x*y*z", "/xyz"),
        ("/a**b", "/a---b"),
        ("/private*", "/private"),
    ],
)
def test_match_wildcard_true(pattern, path):
    assert robots._match(pattern, path) is True


@pytest.mark.parametrize(
    "pattern,path",
    [
        ("/a*b", "/ba"),
        ("/a*b", "/a"),
        ("*.gif", "/images/logo.png"),
        ("/x*y*z", "/xzy"),
        ("/foo*bar", "/fo/bar"),
        ("/a**b", "/a"),
    ],
)
def test_match_wildcard_false(pattern, path):
    assert robots._match(pattern, path) is False


def test_match_wildcard_consumes_left_to_right():
    # The second literal chunk is searched for *after* the first one.
    assert robots._match("/*a*b", "/xaxb") is True
    assert robots._match("/*b*a", "/xaxb") is False


def test_match_leading_wildcard_allows_any_prefix():
    assert robots._match("*admin", "/site/admin") is True
    assert robots._match("*admin", "admin") is True
    assert robots._match("*admin", "/site/user") is False


# ---------------------------------------------------------------------------
# _match: trailing '$' anchor
# ---------------------------------------------------------------------------


def test_match_anchor_requires_exact_end():
    assert robots._match("/foo$", "/foo") is True
    assert robots._match("/foo$", "/foo/") is False
    assert robots._match("/foo$", "/foobar") is False
    assert robots._match("/foo$", "/fo") is False


@pytest.mark.parametrize(
    "path,expected",
    [
        ("/index.php", True),
        ("/a/b.php", True),
        ("/.php", True),
        ("/index.php5", False),
        ("/index.PHP", False),
        ("/index.html", False),
    ],
)
def test_match_anchor_with_wildcard(path, expected):
    assert robots._match("/*.php$", path) is expected


def test_match_anchor_alone_matches_only_empty_path():
    assert robots._match("$", "") is True
    assert robots._match("$", "/") is False
    assert robots._match("$", "/a") is False


def test_match_wildcard_then_anchor_only_matches_empty_path():
    # '*$' strips the anchor leaving '*', whose only literal chunk is empty,
    # so the anchor check compares position 0 against the path length.
    assert robots._match("*$", "") is True
    assert robots._match("*$", "/a") is False


def test_match_trailing_wildcard_before_anchor_requires_exact_path():
    # Documented quirk: a trailing '*' contributes nothing to the position,
    # so '/foo*$' behaves like '/foo$'.
    assert robots._match("/foo*$", "/foo") is True
    assert robots._match("/foo*$", "/foobar") is False


def test_match_anchor_does_not_backtrack():
    # Known limitation: the first occurrence of the literal chunk is taken,
    # so a later occurrence at the very end is not found.
    assert robots._match("/*.php$", "/index.php?x=.php") is False


def test_match_anchor_with_wildcard_between_literals():
    assert robots._match("/a*b*$", "/ab") is True
    assert robots._match("/a*b*$", "/axxb") is True
    assert robots._match("/a*b*$", "/axxbyy") is False


def test_match_double_dollar_leaves_literal_dollar():
    assert robots._match("/a$$", "/a$") is True
    assert robots._match("/a$$", "/a") is False


def test_match_anchor_on_empty_prefix_pattern_with_wildcard():
    assert robots._match("*.gif$", "/logo.gif") is True
    assert robots._match("*.gif$", "/logo.gif?x") is False


# ---------------------------------------------------------------------------
# is_allowed: basics
# ---------------------------------------------------------------------------


def test_is_allowed_no_rules():
    assert robots.is_allowed([], "/anything") is True
    assert robots.is_allowed([], "") is True


def test_is_allowed_unmatched_rules_are_ignored():
    rules = [("disallow", "/private"), ("disallow", "/tmp")]
    assert robots.is_allowed(rules, "/public/index.html") is True


def test_is_allowed_simple_disallow():
    rules = [("disallow", "/private")]
    assert robots.is_allowed(rules, "/private") is False
    assert robots.is_allowed(rules, "/private/page") is False
    assert robots.is_allowed(rules, "/public") is True


def test_is_allowed_simple_allow():
    rules = [("allow", "/private")]
    assert robots.is_allowed(rules, "/private/page") is True
    assert robots.is_allowed(rules, "/other") is True


def test_is_allowed_disallow_root_blocks_everything_nonempty():
    rules = [("disallow", "/")]
    assert robots.is_allowed(rules, "/") is False
    assert robots.is_allowed(rules, "/a/b/c") is False
    # An empty path does not start with '/', so it is not matched.
    assert robots.is_allowed(rules, "") is True


def test_is_allowed_empty_disallow_matches_nothing():
    rules = [("disallow", "")]
    assert robots.is_allowed(rules, "/anything") is True
    assert robots.is_allowed(rules, "") is True


def test_is_allowed_empty_allow_matches_everything():
    rules = [("allow", "")]
    assert robots.is_allowed(rules, "/anything") is True


def test_is_allowed_empty_allow_loses_to_longer_disallow():
    rules = [("allow", ""), ("disallow", "/x")]
    assert robots.is_allowed(rules, "/x/y") is False
    assert robots.is_allowed(rules, "/y") is True


# ---------------------------------------------------------------------------
# is_allowed: longest-pattern-wins
# ---------------------------------------------------------------------------


def test_is_allowed_longer_allow_beats_shorter_disallow():
    rules = [("disallow", "/a/"), ("allow", "/a/b")]
    assert robots.is_allowed(rules, "/a/b") is True
    assert robots.is_allowed(rules, "/a/b/c") is True
    assert robots.is_allowed(rules, "/a/c") is False


def test_is_allowed_longer_disallow_beats_shorter_allow():
    rules = [("allow", "/a/"), ("disallow", "/a/b")]
    assert robots.is_allowed(rules, "/a/b/c") is False
    assert robots.is_allowed(rules, "/a/c") is True


def test_is_allowed_rule_order_irrelevant_for_different_lengths():
    forward = [("disallow", "/a/"), ("allow", "/a/b")]
    backward = list(reversed(forward))
    for path in ("/a/b", "/a/b/c", "/a/x"):
        assert robots.is_allowed(forward, path) == robots.is_allowed(backward, path)


def test_is_allowed_longest_of_many_wins():
    rules = [
        ("disallow", "/"),
        ("allow", "/docs"),
        ("disallow", "/docs/secret"),
        ("allow", "/docs/secret/public"),
    ]
    assert robots.is_allowed(rules, "/other") is False
    assert robots.is_allowed(rules, "/docs/intro") is True
    assert robots.is_allowed(rules, "/docs/secret/a") is False
    assert robots.is_allowed(rules, "/docs/secret/public/a") is True


def test_is_allowed_pattern_length_counts_wildcard_and_anchor_characters():
    # '/x*' (3 chars) loses to '/x/y' (4 chars)
    rules = [("allow", "/x*"), ("disallow", "/x/y")]
    assert robots.is_allowed(rules, "/x/y") is False
    assert robots.is_allowed(rules, "/x/z") is True
    # '/p$' (3 chars) beats '/p' (2 chars)
    rules = [("disallow", "/p"), ("allow", "/p$")]
    assert robots.is_allowed(rules, "/p") is True
    assert robots.is_allowed(rules, "/p/q") is False


def test_is_allowed_equal_length_tie_is_resolved_by_first_rule():
    # Strict '>' comparison means the first rule of the winning length wins.
    assert robots.is_allowed([("allow", "/a"), ("disallow", "/a")], "/a") is True
    assert robots.is_allowed([("disallow", "/a"), ("allow", "/a")], "/a") is False


def test_is_allowed_equal_length_tie_among_same_kind():
    rules = [("disallow", "/a/b"), ("disallow", "/c/d")]
    assert robots.is_allowed(rules, "/a/b") is False
    assert robots.is_allowed(rules, "/c/d") is False


# ---------------------------------------------------------------------------
# is_allowed: wildcards and anchors in rules
# ---------------------------------------------------------------------------


def test_is_allowed_wildcard_disallow():
    rules = [("disallow", "/*.gif")]
    assert robots.is_allowed(rules, "/images/logo.gif") is False
    assert robots.is_allowed(rules, "/images/logo.png") is True


def test_is_allowed_anchored_disallow():
    rules = [("disallow", "/*.php$")]
    assert robots.is_allowed(rules, "/index.php") is False
    assert robots.is_allowed(rules, "/index.php?q=1") is True


def test_is_allowed_anchored_allow_overrides_wildcard_disallow():
    rules = [("disallow", "/*?"), ("allow", "/*?$")]
    assert robots.is_allowed(rules, "/page?") is True
    assert robots.is_allowed(rules, "/page?q=1") is False


def test_is_allowed_query_string_paths():
    rules = [("disallow", "/search"), ("allow", "/search?safe=1")]
    assert robots.is_allowed(rules, "/search?q=x") is False
    assert robots.is_allowed(rules, "/search?safe=1") is True


# ---------------------------------------------------------------------------
# is_allowed: input shapes and unusual kinds
# ---------------------------------------------------------------------------


def test_is_allowed_accepts_lists_as_rules():
    rules = [["disallow", "/a"], ["allow", "/a/b"]]
    assert robots.is_allowed(rules, "/a/x") is False
    assert robots.is_allowed(rules, "/a/b") is True


def test_is_allowed_accepts_generator_of_rules():
    rules = (r for r in [("disallow", "/a"), ("allow", "/a/b")])
    assert robots.is_allowed(rules, "/a/b") is True


def test_is_allowed_unknown_kind_behaves_like_disallow():
    assert robots.is_allowed([("noindex", "/a")], "/a/b") is False
    # Kind matching is case sensitive.
    assert robots.is_allowed([("Allow", "/a")], "/a") is False
    assert robots.is_allowed([("allow", "/a")], "/a") is True


def test_is_allowed_empty_pattern_skip_only_applies_to_exact_disallow_kind():
    # An empty pattern with a non-"disallow" kind is not skipped, matches
    # everything, and is therefore treated as a (non-allow) block.
    assert robots.is_allowed([("Disallow", "")], "/x") is False


def test_is_allowed_does_not_consume_rules_list():
    rules = [("disallow", "/a")]
    assert robots.is_allowed(rules, "/a") is False
    assert robots.is_allowed(rules, "/a") is False
    assert rules == [("disallow", "/a")]


def test_is_allowed_returns_bool():
    assert isinstance(robots.is_allowed([], "/"), bool)
    assert isinstance(robots.is_allowed([("disallow", "/")], "/"), bool)
    assert isinstance(robots.is_allowed([("allow", "/")], "/"), bool)


def test_is_allowed_realistic_ruleset():
    rules = [
        ("disallow", "/admin/"),
        ("disallow", "/tmp/"),
        ("disallow", "/*.pdf$"),
        ("allow", "/admin/public/"),
        ("disallow", ""),
    ]
    assert robots.is_allowed(rules, "/index.html") is True
    assert robots.is_allowed(rules, "/admin/settings") is False
    assert robots.is_allowed(rules, "/admin/public/info") is True
    assert robots.is_allowed(rules, "/tmp/file") is False
    assert robots.is_allowed(rules, "/docs/manual.pdf") is False
    assert robots.is_allowed(rules, "/docs/manual.pdf.html") is True