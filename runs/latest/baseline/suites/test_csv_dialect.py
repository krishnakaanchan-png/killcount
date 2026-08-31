"""Tests for the csv_dialect module."""

import pytest

import csv_dialect


SPEC_VIOLATIONS = []


# ---------------------------------------------------------------- _CANDIDATES


def test_candidates_are_the_four_documented_delimiters():
    assert csv_dialect._CANDIDATES == (",", "\t", ";", "|")


# --------------------------------------------------------------------- _split


def test_split_plain_line():
    assert csv_dialect._split("a,b,c", ",", '"') == ["a", "b", "c"]


def test_split_single_field_when_delimiter_absent():
    assert csv_dialect._split("abc", ",", '"') == ["abc"]


def test_split_empty_line_yields_one_empty_field():
    assert csv_dialect._split("", ",", '"') == [""]


def test_split_only_delimiters_yields_empty_fields():
    assert csv_dialect._split(",,", ",", '"') == ["", "", ""]


def test_split_trailing_delimiter_creates_trailing_empty_field():
    assert csv_dialect._split("a,", ",", '"') == ["a", ""]


def test_split_leading_delimiter_creates_leading_empty_field():
    assert csv_dialect._split(",a", ",", '"') == ["", "a"]


def test_split_honours_quoted_delimiter():
    assert csv_dialect._split('"a,b",c', ",", '"') == ["a,b", "c"]


def test_split_strips_surrounding_quotes():
    assert csv_dialect._split('"a","b"', ",", '"') == ["a", "b"]


def test_split_doubled_quote_inside_quotes_is_literal_quote():
    assert csv_dialect._split('"a""b"', ",", '"') == ['a"b']


def test_split_doubled_quote_only_field():
    assert csv_dialect._split('""""', ",", '"') == ['"']


def test_split_unterminated_quote_swallows_rest_of_line():
    assert csv_dialect._split('"a,b', ",", '"') == ["a,b"]


def test_split_quote_in_middle_of_field():
    assert csv_dialect._split('a"b"c', ",", '"') == ["abc"]


def test_split_quoted_section_starting_mid_field():
    assert csv_dialect._split('a"b,c"d', ",", '"') == ["ab,cd"]


def test_split_empty_quoted_field():
    assert csv_dialect._split('a,"",b', ",", '"') == ["a", "", "b"]


def test_split_with_tab_delimiter():
    assert csv_dialect._split("a\tb\tc", "\t", '"') == ["a", "b", "c"]


def test_split_with_semicolon_delimiter():
    assert csv_dialect._split("a;b", ";", '"') == ["a", "b"]


def test_split_with_pipe_delimiter():
    assert csv_dialect._split("a|b|c|d", "|", '"') == ["a", "b", "c", "d"]


def test_split_with_custom_quote_character():
    assert csv_dialect._split("'a,b',c", ",", "'") == ["a,b", "c"]


def test_split_default_quote_is_not_special_for_custom_quote():
    assert csv_dialect._split("'a\"b',c", ",", "'") == ['a"b', "c"]


def test_split_other_delimiters_are_plain_text():
    assert csv_dialect._split("a;b\tc|d,e", ",", '"') == ["a;b\tc|d", "e"]


def test_split_returns_list_of_strings():
    fields = csv_dialect._split('x,"y,z"', ",", '"')
    assert isinstance(fields, list)
    assert all(isinstance(f, str) for f in fields)


# ---------------------------------------------------------------------- sniff


def test_sniff_comma():
    assert csv_dialect.sniff("a,b,c\nd,e,f") == ","


def test_sniff_tab():
    assert csv_dialect.sniff("a\tb\nc\td") == "\t"


def test_sniff_semicolon():
    assert csv_dialect.sniff("a;b;c\nd;e;f\ng;h;i") == ";"


def test_sniff_pipe():
    assert csv_dialect.sniff("a|b\nc|d") == "|"


def test_sniff_single_line_sample():
    assert csv_dialect.sniff("a,b,c") == ","


def test_sniff_empty_sample_returns_none():
    assert csv_dialect.sniff("") is None


def test_sniff_blank_lines_only_returns_none():
    assert csv_dialect.sniff("\n\n") is None


def test_sniff_whitespace_only_sample_returns_none():
    assert csv_dialect.sniff("   \n\t\n") is None


def test_sniff_no_delimiter_returns_none():
    assert csv_dialect.sniff("abc\ndef\nghi") is None


def test_sniff_rejects_single_field_delimiters():
    # every candidate yields exactly one field on every line
    assert csv_dialect.sniff("hello world\ngoodbye world") is None


def test_sniff_rejects_inconsistent_field_counts():
    assert csv_dialect.sniff("a,b\nc,d,e") is None


def test_sniff_blank_lines_are_ignored():
    assert csv_dialect.sniff("a,b\n\nc,d\n") == ","


def test_sniff_trailing_newline_does_not_break_detection():
    assert csv_dialect.sniff("a,b\nc,d\n") == ","


def test_sniff_prefers_highest_field_count():
    # comma yields 2 fields per line, tab yields 3
    assert csv_dialect.sniff("a,b\tc\td\ne,f\tg\th") == "\t"


def test_sniff_prefers_highest_field_count_comma_wins():
    # comma yields 3 fields per line, semicolon only 2
    assert csv_dialect.sniff("a,b;c,d\ne,f;g,h") == ","


def test_sniff_pipe_beats_semicolon_on_higher_count():
    assert csv_dialect.sniff("a;b|c|d\ne;f|g|h") == "|"


def test_sniff_ties_resolved_in_candidate_order():
    # semicolon and pipe both give two fields per line; semicolon comes first
    assert csv_dialect.sniff("a;b|c\nd;e|f") == ";"


def test_sniff_comma_wins_tie_against_tab():
    assert csv_dialect.sniff("a,b\tc\nd,e\tf") == ","


def test_sniff_ignores_delimiters_inside_quotes():
    sample = 'name,city\n"Doe, John",Berlin\n"Roe, Jane",Paris'
    assert csv_dialect.sniff(sample) == ","


def test_sniff_quoted_field_prevents_false_positive_delimiter():
    # without quote handling the semicolon count would differ per line
    sample = 'x,"a;b;c"\ny,"d;e"'
    assert csv_dialect.sniff(sample) == ","


def test_sniff_custom_quote_character_used():
    sample = "'a,b',c\n'a,b,c',d"
    assert csv_dialect.sniff(sample, quote="'") == ","


def test_sniff_default_quote_does_not_understand_custom_quote():
    sample = "'a,b',c\n'a,b,c',d"
    assert csv_dialect.sniff(sample) is None


def test_sniff_quote_keyword_can_be_passed_positionally():
    sample = "'a,b',c\n'a,b,c',d"
    assert csv_dialect.sniff(sample, "'") == ","


def test_sniff_unterminated_quote_makes_counts_inconsistent():
    assert csv_dialect.sniff('"a,b\nc,d') is None


def test_sniff_crlf_line_endings():
    assert csv_dialect.sniff("a;b\r\nc;d\r\n") == ";"


def test_sniff_return_value_is_a_candidate_or_none():
    result = csv_dialect.sniff("a|b\nc|d")
    assert result in csv_dialect._CANDIDATES


def test_sniff_many_columns():
    sample = "\n".join(",".join(str(i) for i in range(10)) for _ in range(5))
    assert csv_dialect.sniff(sample) == ","


def test_sniff_empty_fields_still_counted():
    assert csv_dialect.sniff(",,\n,,") == ","