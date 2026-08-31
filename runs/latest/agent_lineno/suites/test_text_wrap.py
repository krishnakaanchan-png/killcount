import pytest

import text_wrap


def test_wrap_empty_string_returns_empty_list():
    assert text_wrap.wrap("", 10) == []


def test_wrap_whitespace_only_returns_empty_list():
    assert text_wrap.wrap("   \t\n  ", 10) == []


def test_wrap_single_word_shorter_than_width():
    assert text_wrap.wrap("hello", 10) == ["hello"]


def test_wrap_single_word_exactly_width():
    assert text_wrap.wrap("hello", 5) == ["hello"]


def test_wrap_single_word_longer_than_width_is_not_broken():
    assert text_wrap.wrap("hello", 3) == ["hello"]


def test_wrap_exact_fit_of_two_words_joins_them():
    # 3 + 1 + 3 == 7 fits exactly
    assert text_wrap.wrap("aaa bbb", 7) == ["aaa bbb"]


def test_wrap_one_char_over_splits():
    # 3 + 1 + 3 == 7 > 6
    assert text_wrap.wrap("aaa bbb", 6) == ["aaa", "bbb"]


def test_wrap_greedy_packing():
    assert text_wrap.wrap("aa bb cc dd", 5) == ["aa bb", "cc dd"]


def test_wrap_minimal_pair_exact_width():
    assert text_wrap.wrap("a b", 3) == ["a b"]


def test_wrap_minimal_pair_too_narrow():
    assert text_wrap.wrap("a b", 2) == ["a", "b"]


def test_wrap_width_one_puts_every_word_on_own_line():
    assert text_wrap.wrap("a bb c", 1) == ["a", "bb", "c"]


def test_wrap_collapses_runs_of_whitespace():
    assert text_wrap.wrap("a\t\nb   c", 5) == ["a b c"]


def test_wrap_long_word_gets_own_line_between_others():
    assert text_wrap.wrap("ab enormous cd", 5) == ["ab", "enormous", "cd"]


def test_wrap_no_leading_or_trailing_spaces():
    lines = text_wrap.wrap("  the quick   brown fox jumps  ", 9)
    assert lines == ["the quick", "brown fox", "jumps"]
    for line in lines:
        assert line == line.strip()


def test_wrap_last_line_is_emitted():
    assert text_wrap.wrap("aaaa bb", 4) == ["aaaa", "bb"]


def test_wrap_first_word_is_used_once():
    assert text_wrap.wrap("x y z", 20) == ["x y z"]


def test_wrap_width_zero_raises():
    with pytest.raises(ValueError) as excinfo:
        text_wrap.wrap("a", 0)
    assert str(excinfo.value) == "width must be at least 1"


def test_wrap_negative_width_raises():
    with pytest.raises(ValueError, match="width must be at least 1"):
        text_wrap.wrap("a", -3)


def test_wrap_width_zero_raises_even_for_empty_text():
    with pytest.raises(ValueError) as excinfo:
        text_wrap.wrap("", 0)
    assert excinfo.value.args == ("width must be at least 1",)


def test_wrap_width_one_does_not_raise():
    assert text_wrap.wrap("a", 1) == ["a"]


def test_truncate_shorter_text_unchanged():
    assert text_wrap.truncate("hello", 10) == "hello"


def test_truncate_exact_limit_unchanged():
    assert text_wrap.truncate("hello", 5) == "hello"


def test_truncate_one_over_limit():
    assert text_wrap.truncate("hello", 4) == "h..."


def test_truncate_result_length_within_limit():
    result = text_wrap.truncate("abcdefghij", 6)
    assert result == "abc..."
    assert len(result) == 6


def test_truncate_suffix_as_long_as_limit_returns_suffix():
    assert text_wrap.truncate("hello", 3) == "..."


def test_truncate_suffix_longer_than_limit_is_cut():
    assert text_wrap.truncate("hello", 2) == ".."
    assert text_wrap.truncate("hello", 1) == "."


def test_truncate_zero_limit_returns_empty_string():
    assert text_wrap.truncate("hello", 0) == ""


def test_truncate_zero_limit_empty_text_unchanged():
    assert text_wrap.truncate("", 0) == ""


def test_truncate_negative_limit_raises():
    with pytest.raises(ValueError) as excinfo:
        text_wrap.truncate("hello", -1)
    assert str(excinfo.value) == "limit must not be negative"


def test_truncate_negative_limit_raises_message_args():
    with pytest.raises(ValueError) as excinfo:
        text_wrap.truncate("", -5)
    assert excinfo.value.args == ("limit must not be negative",)


def test_truncate_strips_only_trailing_whitespace_before_suffix():
    assert text_wrap.truncate("ab   cd", 6) == "ab..."


def test_truncate_keeps_leading_whitespace():
    assert text_wrap.truncate(" ab   cd", 7) == " ab..."


def test_truncate_custom_suffix():
    assert text_wrap.truncate("abcdefgh", 5, "*") == "abcd*"


def test_truncate_custom_long_suffix():
    assert text_wrap.truncate("abcdefgh", 6, "[..]") == "ab[..]"


def test_truncate_suffix_one_shorter_than_limit():
    assert text_wrap.truncate("xyzw", 3, "..") == "x.."


def test_truncate_empty_suffix_is_plain_cut():
    assert text_wrap.truncate("abcdef", 3, "") == "abc"


def test_truncate_empty_suffix_zero_limit():
    assert text_wrap.truncate("abcdef", 0, "") == ""


def test_truncate_long_suffix_with_small_limit_returns_prefix_of_suffix():
    assert text_wrap.truncate("abcdef", 2, "[snip]") == "[s"
    assert text_wrap.truncate("abcdef", 5, "[snip]") == "[snip"