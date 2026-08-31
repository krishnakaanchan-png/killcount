import pytest

import text_wrap


def test_wrap_empty_string_returns_empty_list():
    assert text_wrap.wrap("", 10) == []


def test_wrap_whitespace_only_returns_empty_list():
    assert text_wrap.wrap("   \t\n  ", 5) == []


def test_wrap_width_zero_raises_with_message():
    with pytest.raises(ValueError, match="width must be at least 1"):
        text_wrap.wrap("hello", 0)


def test_wrap_negative_width_raises_with_message():
    with pytest.raises(ValueError) as exc:
        text_wrap.wrap("hello", -3)
    assert str(exc.value) == "width must be at least 1"


def test_wrap_width_one_is_allowed():
    assert text_wrap.wrap("a b c", 1) == ["a", "b", "c"]


def test_wrap_single_word_fits():
    assert text_wrap.wrap("hello", 10) == ["hello"]


def test_wrap_single_word_longer_than_width():
    assert text_wrap.wrap("hello", 3) == ["hello"]


def test_wrap_exact_fit_boundary():
    assert text_wrap.wrap("ab cd", 5) == ["ab cd"]


def test_wrap_one_short_of_fit():
    assert text_wrap.wrap("ab cd", 4) == ["ab", "cd"]


def test_wrap_first_word_not_duplicated():
    assert text_wrap.wrap("a b", 10) == ["a b"]


def test_wrap_last_line_is_emitted():
    assert text_wrap.wrap("aaa bbb ccc", 7) == ["aaa bbb", "ccc"]


def test_wrap_greedy_packing():
    text = "the quick brown fox jumps over the lazy dog"
    assert text_wrap.wrap(text, 10) == [
        "the quick",
        "brown fox",
        "jumps over",
        "the lazy",
        "dog",
    ]


def test_wrap_long_word_gets_its_own_line():
    result = text_wrap.wrap("hello supercalifragilistic hi", 5)
    assert result == ["hello", "supercalifragilistic", "hi"]


def test_wrap_collapses_whitespace_runs():
    assert text_wrap.wrap("  a\t\tb\n\nc  ", 5) == ["a b c"]


def test_wrap_no_leading_or_trailing_spaces():
    text = "alpha beta gamma delta epsilon zeta"
    for line in text_wrap.wrap(text, 12):
        assert line == line.strip()
        assert "  " not in line


def test_wrap_all_lines_within_width_unless_single_long_word():
    text = "aa bbb cccc ddddd ee f"
    for line in text_wrap.wrap(text, 8):
        assert len(line) <= 8


def test_truncate_negative_limit_raises_with_message():
    with pytest.raises(ValueError, match="limit must not be negative"):
        text_wrap.truncate("hello", -1)


def test_truncate_negative_limit_message_exact():
    with pytest.raises(ValueError) as exc:
        text_wrap.truncate("hello", -10)
    assert str(exc.value) == "limit must not be negative"


def test_truncate_zero_limit_is_allowed():
    assert text_wrap.truncate("hello", 0) == ""


def test_truncate_short_text_unchanged():
    assert text_wrap.truncate("hi", 10) == "hi"


def test_truncate_text_exactly_at_limit_unchanged():
    assert text_wrap.truncate("abc", 3) == "abc"


def test_truncate_one_over_limit():
    assert text_wrap.truncate("abcde", 4) == "a..."


def test_truncate_suffix_length_equals_limit():
    assert text_wrap.truncate("abcdef", 3) == "..."


def test_truncate_suffix_longer_than_limit():
    assert text_wrap.truncate("abcdef", 2) == ".."


def test_truncate_strips_trailing_whitespace_before_suffix():
    assert text_wrap.truncate("abc   def", 7) == "abc..."


def test_truncate_result_uses_limit_minus_suffix():
    assert text_wrap.truncate("abcdefgh", 5) == "ab..."
    assert len(text_wrap.truncate("abcdefgh", 5)) == 5


def test_truncate_custom_suffix():
    assert text_wrap.truncate("abcdefgh", 6, ">>") == "abcd>>"


def test_truncate_empty_suffix():
    assert text_wrap.truncate("abcdefgh", 4, "") == "abcd"


def test_truncate_empty_text():
    assert text_wrap.truncate("", 0) == ""
    assert text_wrap.truncate("", 5) == ""