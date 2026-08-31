"""Test suite for text_wrap.py"""

import random
import string

import pytest

import text_wrap


SPEC_VIOLATIONS = []


# ---------------------------------------------------------------- wrap: basics


def test_wrap_returns_empty_list_for_empty_string():
    assert text_wrap.wrap("", 10) == []


def test_wrap_returns_empty_list_for_whitespace_only():
    assert text_wrap.wrap("   \t\n  ", 10) == []


def test_wrap_single_word_shorter_than_width():
    assert text_wrap.wrap("hello", 10) == ["hello"]


def test_wrap_single_word_exactly_width():
    assert text_wrap.wrap("hello", 5) == ["hello"]


def test_wrap_simple_two_lines():
    assert text_wrap.wrap("the quick brown fox", 9) == ["the quick", "brown fox"]


def test_wrap_all_words_fit_on_one_line():
    assert text_wrap.wrap("a b c d", 100) == ["a b c d"]


def test_wrap_exact_fit_boundary_inclusive():
    # "aa bb" is exactly 5 characters, so it must stay on one line.
    assert text_wrap.wrap("aa bb", 5) == ["aa bb"]


def test_wrap_one_over_boundary_splits():
    # "aa bb" is 5 characters, width 4 forces a split.
    assert text_wrap.wrap("aa bb", 4) == ["aa", "bb"]


# ----------------------------------------------------- wrap: whitespace handling


def test_wrap_collapses_runs_of_spaces():
    assert text_wrap.wrap("alpha     beta", 20) == ["alpha beta"]


def test_wrap_treats_tabs_and_newlines_as_whitespace():
    assert text_wrap.wrap("alpha\tbeta\ngamma", 40) == ["alpha beta gamma"]


def test_wrap_strips_leading_and_trailing_whitespace():
    assert text_wrap.wrap("   hi there   ", 40) == ["hi there"]


def test_wrap_no_line_has_leading_or_trailing_space():
    text = "  one   two \t three\nfour     five  "
    for line in text_wrap.wrap(text, 7):
        assert line == line.strip()
        assert line != ""


# ------------------------------------------------------------ wrap: long words


def test_wrap_long_word_gets_its_own_line_unbroken():
    lines = text_wrap.wrap("supercalifragilistic", 5)
    assert lines == ["supercalifragilistic"]


def test_wrap_long_word_between_short_words():
    lines = text_wrap.wrap("ab cd enormouslylongword ef", 6)
    assert lines == ["ab cd", "enormouslylongword", "ef"]


def test_wrap_long_word_first():
    lines = text_wrap.wrap("enormouslylongword ab cd", 6)
    assert lines == ["enormouslylongword", "ab cd"]


def test_wrap_consecutive_long_words_each_on_own_line():
    lines = text_wrap.wrap("aaaaaaa bbbbbbb", 3)
    assert lines == ["aaaaaaa", "bbbbbbb"]


def test_wrap_width_one_puts_every_word_on_its_own_line():
    assert text_wrap.wrap("a bb c", 1) == ["a", "bb", "c"]


# -------------------------------------------------------------- wrap: validation


@pytest.mark.parametrize("bad_width", [0, -1, -100])
def test_wrap_raises_value_error_for_width_below_one(bad_width):
    with pytest.raises(ValueError):
        text_wrap.wrap("some text", bad_width)


def test_wrap_raises_before_looking_at_text():
    with pytest.raises(ValueError):
        text_wrap.wrap("", 0)


def test_wrap_value_error_message_mentions_width():
    with pytest.raises(ValueError) as excinfo:
        text_wrap.wrap("x", 0)
    assert "width" in str(excinfo.value)


# ------------------------------------------------------------- wrap: properties


def _words_of(text):
    return text.split()


def test_wrap_preserves_all_words_in_order():
    text = "the quick brown fox jumps over the lazy dog"
    for width in range(1, 30):
        lines = text_wrap.wrap(text, width)
        assert " ".join(lines).split() == _words_of(text)


def test_wrap_lines_within_width_unless_single_long_word():
    text = "a bb ccc dddd eeeee ffffff ggggggg"
    for width in range(1, 12):
        for line in text_wrap.wrap(text, width):
            if len(line) > width:
                assert " " not in line


def test_wrap_is_greedy_no_word_could_move_up():
    text = "alpha beta gamma delta epsilon zeta eta theta iota"
    for width in range(3, 25):
        lines = text_wrap.wrap(text, width)
        for i in range(len(lines) - 1):
            first_next = lines[i + 1].split()[0]
            assert len(lines[i]) + 1 + len(first_next) > width


def test_wrap_random_inputs_satisfy_invariants():
    rng = random.Random(20240607)
    for _ in range(200):
        n_words = rng.randint(0, 12)
        words = [
            "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(1, 12)))
            for _ in range(n_words)
        ]
        text = "  ".join(words)
        width = rng.randint(1, 15)
        lines = text_wrap.wrap(text, width)
        assert " ".join(lines).split() == words
        for line in lines:
            assert line == line.strip()
            if len(line) > width:
                assert " " not in line


def test_wrap_returns_list_of_strings():
    lines = text_wrap.wrap("one two three", 5)
    assert isinstance(lines, list)
    assert all(isinstance(line, str) for line in lines)


# ------------------------------------------------------------ truncate: basics


def test_truncate_short_text_unchanged():
    assert text_wrap.truncate("hello", 10) == "hello"


def test_truncate_exact_length_unchanged():
    assert text_wrap.truncate("hello", 5) == "hello"


def test_truncate_empty_text_unchanged():
    assert text_wrap.truncate("", 5) == ""
    assert text_wrap.truncate("", 0) == ""


def test_truncate_basic_shortening():
    assert text_wrap.truncate("abcdefghij", 8) == "abcde..."


def test_truncate_result_respects_limit():
    assert len(text_wrap.truncate("abcdefghij", 8)) == 8


def test_truncate_strips_trailing_whitespace_before_suffix():
    assert text_wrap.truncate("abcd efghij", 8) == "abcd..."


def test_truncate_strips_multiple_trailing_spaces():
    assert text_wrap.truncate("ab    cdefgh", 9) == "ab..."


# ------------------------------------------------------------ truncate: suffix


def test_truncate_custom_suffix():
    assert text_wrap.truncate("abcdefghij", 6, suffix="~") == "abcde~"


def test_truncate_empty_suffix_is_plain_cut():
    assert text_wrap.truncate("abcdefghij", 4, suffix="") == "abcd"


def test_truncate_empty_suffix_strips_trailing_space():
    assert text_wrap.truncate("abc defghi", 4, suffix="") == "abc"


def test_truncate_suffix_equal_to_limit():
    assert text_wrap.truncate("abcdefghij", 3) == "..."


def test_truncate_suffix_longer_than_limit_is_cut():
    assert text_wrap.truncate("abcdefghij", 2) == ".."
    assert text_wrap.truncate("abcdefghij", 1) == "."


def test_truncate_limit_zero_gives_empty_string():
    assert text_wrap.truncate("abcdefghij", 0) == ""


def test_truncate_limit_zero_with_empty_suffix():
    assert text_wrap.truncate("abcdefghij", 0, suffix="") == ""


def test_truncate_long_suffix_with_short_limit():
    assert text_wrap.truncate("abcdefghij", 4, suffix="[more]") == "[mor"


# -------------------------------------------------------- truncate: validation


@pytest.mark.parametrize("bad_limit", [-1, -5, -100])
def test_truncate_raises_value_error_for_negative_limit(bad_limit):
    with pytest.raises(ValueError):
        text_wrap.truncate("hello", bad_limit)


def test_truncate_negative_limit_message_mentions_limit():
    with pytest.raises(ValueError) as excinfo:
        text_wrap.truncate("hello", -1)
    assert "limit" in str(excinfo.value)


def test_truncate_negative_limit_raises_even_for_empty_text():
    with pytest.raises(ValueError):
        text_wrap.truncate("", -1)


# --------------------------------------------------------- truncate: properties


def test_truncate_never_exceeds_limit():
    text = "the quick brown fox jumps over the lazy dog"
    for limit in range(0, len(text) + 5):
        for suffix in ("", ".", "...", "[...]"):
            result = text_wrap.truncate(text, limit, suffix=suffix)
            assert len(result) <= limit


def test_truncate_is_prefix_plus_suffix_when_shortened():
    text = "abcdefghijklmnop"
    suffix = "..."
    for limit in range(len(suffix) + 1, len(text)):
        result = text_wrap.truncate(text, limit, suffix=suffix)
        assert result.endswith(suffix)
        head = result[: -len(suffix)]
        assert text.startswith(head)


def test_truncate_unchanged_whenever_within_limit():
    text = "abcdef"
    for limit in range(len(text), len(text) + 6):
        assert text_wrap.truncate(text, limit) == text


def test_truncate_random_inputs_respect_limit():
    rng = random.Random(987654321)
    alphabet = string.ascii_letters + "   "
    for _ in range(300):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        limit = rng.randint(0, 35)
        suffix = rng.choice(["", ".", "...", "->", "[cut]"])
        result = text_wrap.truncate(text, limit, suffix=suffix)
        assert len(result) <= limit
        if len(text) <= limit:
            assert result == text


def test_truncate_does_not_mutate_input():
    text = "abcdefghij"
    text_wrap.truncate(text, 4)
    assert text == "abcdefghij"


# ------------------------------------------------------------------ integration


def test_wrap_then_truncate_lines():
    text = "the quick brown fox jumps over the lazy dog"
    lines = text_wrap.wrap(text, 12)
    shortened = [text_wrap.truncate(line, 8) for line in lines]
    assert all(len(line) <= 8 for line in shortened)
    assert len(shortened) == len(lines)