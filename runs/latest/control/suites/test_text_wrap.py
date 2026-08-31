import pytest

import text_wrap


# ---------------------------------------------------------------- wrap: errors

def test_wrap_width_zero_raises():
    with pytest.raises(ValueError):
        text_wrap.wrap("hello world", 0)


def test_wrap_negative_width_raises():
    with pytest.raises(ValueError):
        text_wrap.wrap("hello world", -5)


def test_wrap_width_one_is_allowed():
    assert text_wrap.wrap("a b", 1) == ["a", "b"]


def test_wrap_error_message_mentions_width():
    with pytest.raises(ValueError) as exc:
        text_wrap.wrap("x", 0)
    assert "width" in str(exc.value)


def test_wrap_width_check_happens_before_empty_check():
    with pytest.raises(ValueError):
        text_wrap.wrap("", 0)


# ------------------------------------------------------------- wrap: emptiness

def test_wrap_empty_string_returns_empty_list():
    assert text_wrap.wrap("", 10) == []


def test_wrap_whitespace_only_returns_empty_list():
    assert text_wrap.wrap("   \t\n  ", 10) == []


# ---------------------------------------------------------- wrap: basic greedy

def test_wrap_single_word_fits():
    assert text_wrap.wrap("hello", 10) == ["hello"]


def test_wrap_all_words_on_one_line():
    assert text_wrap.wrap("a b c", 10) == ["a b c"]


def test_wrap_greedy_packing():
    assert text_wrap.wrap("aa bb cc dd", 5) == ["aa bb", "cc dd"]


def test_wrap_exact_fit_including_space():
    # 2 + 1 + 2 == 5, so both words share the line
    assert text_wrap.wrap("ab cd", 5) == ["ab cd"]


def test_wrap_one_char_too_long_including_space():
    # 2 + 1 + 2 == 5 > 4, so the words are split
    assert text_wrap.wrap("ab cd", 4) == ["ab", "cd"]


def test_wrap_three_words_boundary():
    assert text_wrap.wrap("ab cd ef", 5) == ["ab cd", "ef"]


def test_wrap_classic_sentence():
    text = "the quick brown fox jumps over the lazy dog"
    assert text_wrap.wrap(text, 10) == [
        "the quick",
        "brown fox",
        "jumps over",
        "the lazy",
        "dog",
    ]


def test_wrap_lines_respect_width_when_words_short():
    text = "one two three four five six seven eight nine ten"
    for line in text_wrap.wrap(text, 12):
        assert len(line) <= 12


# ------------------------------------------------- wrap: whitespace and words

def test_wrap_collapses_whitespace_runs():
    assert text_wrap.wrap("a   b", 3) == ["a b"]


def test_wrap_splits_on_tabs_and_newlines():
    assert text_wrap.wrap("a\tb\nc", 5) == ["a b c"]


def test_wrap_strips_leading_and_trailing_whitespace():
    assert text_wrap.wrap("   hello world   ", 11) == ["hello world"]


def test_wrap_no_line_has_leading_or_trailing_space():
    text = "  alpha   beta gamma delta   epsilon  "
    for line in text_wrap.wrap(text, 11):
        assert line == line.strip()
        assert "  " not in line


# ------------------------------------------------------ wrap: overlong words

def test_wrap_long_word_not_broken():
    assert text_wrap.wrap("hello", 3) == ["hello"]


def test_wrap_long_word_gets_own_line():
    assert text_wrap.wrap("a extraordinarily b", 3) == ["a", "extraordinarily", "b"]


def test_wrap_long_word_between_short_ones():
    assert text_wrap.wrap("ab longishword cd", 6) == ["ab", "longishword", "cd"]


def test_wrap_returns_a_list():
    result = text_wrap.wrap("a b", 10)
    assert isinstance(result, list)
    assert all(isinstance(item, str) for item in result)


def test_wrap_all_words_preserved_in_order():
    text = "alpha beta gamma delta epsilon zeta"
    joined = " ".join(text_wrap.wrap(text, 7))
    assert joined.split() == text.split()


# ------------------------------------------------------------ truncate: errors

def test_truncate_negative_limit_raises():
    with pytest.raises(ValueError):
        text_wrap.truncate("hello", -1)


def test_truncate_error_message_mentions_limit():
    with pytest.raises(ValueError) as exc:
        text_wrap.truncate("hello", -3)
    assert "limit" in str(exc.value)


def test_truncate_limit_zero_does_not_raise():
    assert text_wrap.truncate("hello", 0) == ""


# --------------------------------------------------------- truncate: no change

def test_truncate_short_text_unchanged():
    assert text_wrap.truncate("hi", 10) == "hi"


def test_truncate_exact_length_unchanged():
    assert text_wrap.truncate("hello", 5) == "hello"


def test_truncate_empty_text_unchanged():
    assert text_wrap.truncate("", 5) == ""


def test_truncate_empty_text_zero_limit():
    assert text_wrap.truncate("", 0) == ""


def test_truncate_preserves_internal_whitespace_when_short():
    assert text_wrap.truncate("a  b   c", 20) == "a  b   c"


def test_truncate_does_not_strip_when_within_limit():
    assert text_wrap.truncate("hi   ", 10) == "hi   "


# ------------------------------------------------------- truncate: suffix wins

def test_truncate_limit_equals_suffix_length():
    assert text_wrap.truncate("hello world", 3) == "..."


def test_truncate_limit_below_suffix_length():
    assert text_wrap.truncate("hello world", 2) == ".."


def test_truncate_limit_one():
    assert text_wrap.truncate("hello world", 1) == "."


def test_truncate_long_suffix_is_cut():
    assert text_wrap.truncate("hello world", 4, suffix="[snip]") == "[sni"


# ---------------------------------------------------- truncate: normal cutting

def test_truncate_basic():
    assert text_wrap.truncate("abcdefgh", 5) == "ab..."


def test_truncate_result_within_limit():
    assert len(text_wrap.truncate("abcdefgh", 5)) == 5


def test_truncate_just_above_suffix_length():
    assert text_wrap.truncate("hello", 4) == "h..."


def test_truncate_strips_trailing_space_before_suffix():
    assert text_wrap.truncate("ab cdef", 6) == "ab..."


def test_truncate_strips_multiple_trailing_spaces():
    assert text_wrap.truncate("a    bcdef", 8) == "a..."


def test_truncate_no_strip_when_cut_ends_on_letter():
    assert text_wrap.truncate("abcdef ghij", 8) == "abcde..."


def test_truncate_custom_short_suffix():
    assert text_wrap.truncate("abcdefgh", 5, suffix="*") == "abcd*"


def test_truncate_empty_suffix_is_plain_cut():
    assert text_wrap.truncate("abcdefgh", 3, suffix="") == "abc"


def test_truncate_empty_suffix_zero_limit():
    assert text_wrap.truncate("abcdefgh", 0, suffix="") == ""


def test_truncate_suffix_is_appended_at_end():
    result = text_wrap.truncate("the quick brown fox", 10)
    assert result.endswith("...")
    assert result == "the qui..."


def test_truncate_never_exceeds_limit():
    text = "a b cdefg hij   klmnop"
    for limit in range(0, 25):
        assert len(text_wrap.truncate(text, limit)) <= limit