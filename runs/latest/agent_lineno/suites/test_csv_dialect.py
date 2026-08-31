import pytest

import csv_dialect


SPEC_VIOLATIONS = []


# --- _split -----------------------------------------------------------------

def test_split_plain_fields():
    assert csv_dialect._split("a,b,c", ",", '"') == ["a", "b", "c"]


def test_split_empty_line_yields_one_empty_field():
    assert csv_dialect._split("", ",", '"') == [""]


def test_split_trailing_delimiter_gives_trailing_empty_field():
    assert csv_dialect._split("a,", ",", '"') == ["a", ""]


def test_split_leading_and_consecutive_delimiters():
    assert csv_dialect._split(",a,,b", ",", '"') == ["", "a", "", "b"]


def test_split_no_delimiter_present():
    assert csv_dialect._split("abc", ",", '"') == ["abc"]


def test_split_quotes_protect_delimiter():
    assert csv_dialect._split('a,"b,c",d', ",", '"') == ["a", "b,c", "d"]


def test_split_quote_characters_are_stripped():
    assert csv_dialect._split('"a"', ",", '"') == ["a"]


def test_split_quotes_in_middle_of_field():
    assert csv_dialect._split('a"b"c', ",", '"') == ["abc"]


def test_split_doubled_quote_becomes_single_quote():
    assert csv_dialect._split('"a""b"', ",", '"') == ['a"b']


def test_split_doubled_quote_then_more_fields():
    assert csv_dialect._split('"a""b",c', ",", '"') == ['a"b', "c"]


def test_split_doubled_quote_at_very_end_of_line():
    assert csv_dialect._split('"a""', ",", '"') == ['a"']


def test_split_unterminated_quote_swallows_rest_of_line():
    assert csv_dialect._split('a,"b,c', ",", '"') == ["a", "b,c"]


def test_split_empty_quoted_field():
    assert csv_dialect._split('a,"",b', ",", '"') == ["a", "", "b"]


def test_split_reopened_quotes_in_same_field():
    assert csv_dialect._split('"a","b,c"', ",", '"') == ["a", "b,c"]


def test_split_with_tab_delimiter():
    assert csv_dialect._split("a\tb\tc", "\t", '"') == ["a", "b", "c"]


def test_split_custom_quote_character():
    assert csv_dialect._split("a,'b,c',d", ",", "'") == ["a", "b,c", "d"]
    assert csv_dialect._split('a,"b,c",d', ",", "'") == ["a", '"b', 'c"', "d"]


def test_split_quote_equal_to_nothing_special_for_other_quote():
    # the double-quote is just data when quote is a single quote
    assert csv_dialect._split('"a"', ",", "'") == ['"a"']


# --- sniff ------------------------------------------------------------------

def test_sniff_comma():
    assert csv_dialect.sniff("a,b,c\nd,e,f") == ","


def test_sniff_tab():
    assert csv_dialect.sniff("a\tb\tc\nd\te\tf") == "\t"


def test_sniff_semicolon():
    assert csv_dialect.sniff("a;b;c\nd;e;f") == ";"


def test_sniff_pipe():
    assert csv_dialect.sniff("a|b|c\nd|e|f") == "|"


def test_sniff_single_line():
    assert csv_dialect.sniff("a,b") == ","


def test_sniff_two_fields_is_enough():
    assert csv_dialect.sniff("a,b\nc,d") == ","


def test_sniff_highest_field_count_wins():
    # comma gives 2 fields per line, semicolon gives 3
    assert csv_dialect.sniff("a,b;c;d\ne,f;g;h") == ";"


def test_sniff_highest_count_wins_even_when_later_candidate_is_smaller():
    # semicolon gives 4, pipe gives 2
    assert csv_dialect.sniff("a;b;c;d|e\nf;g;h;i|j") == ";"


def test_sniff_tie_keeps_earlier_candidate():
    # comma and semicolon both split into 2 fields; comma comes first
    assert csv_dialect.sniff("a,b;c\nd,e;f") == ","


def test_sniff_tie_pipe_vs_tab_keeps_tab():
    assert csv_dialect.sniff("a\tb|c\nd\te|f") == "\t"


def test_sniff_inconsistent_counts_rejected():
    assert csv_dialect.sniff("a,b\nc,d,e") is None


def test_sniff_inconsistent_counts_falls_back_to_consistent_candidate():
    assert csv_dialect.sniff("a,b;c\nd,e,f;g") == ";"


def test_sniff_no_delimiter_returns_none():
    assert csv_dialect.sniff("abc\ndef") is None


def test_sniff_empty_sample_returns_none():
    assert csv_dialect.sniff("") is None


def test_sniff_whitespace_only_sample_returns_none():
    assert csv_dialect.sniff("\n   \n\t\n") is None


def test_sniff_blank_lines_are_ignored():
    assert csv_dialect.sniff("a,b\n\n   \nc,d\n") == ","


def test_sniff_trailing_newline_ignored():
    assert csv_dialect.sniff("a;b;c\n") == ";"


def test_sniff_quoted_delimiters_do_not_count():
    assert csv_dialect.sniff('"a,b",c\n"d,e",f') == ","


def test_sniff_quoting_can_change_the_winner():
    sample = '"a;b;c",x\n"d;e;f",y'
    assert csv_dialect.sniff(sample) == ","
    # without quote handling the semicolons would win
    assert csv_dialect.sniff(sample, quote="!") == ";"


def test_sniff_custom_quote_character():
    sample = "'a,b',x,y\n'c,d',z,w"
    assert csv_dialect.sniff(sample, quote="'") == ","


def test_sniff_default_quote_is_double_quote():
    sample = '"a,b",x\n"c,d",y'
    assert csv_dialect.sniff(sample) == csv_dialect.sniff(sample, quote='"')
    assert csv_dialect.sniff(sample) == ","


def test_sniff_candidates_are_the_documented_four():
    assert csv_dialect._CANDIDATES == (",", "\t", ";", "|")


def test_sniff_other_separators_not_considered():
    assert csv_dialect.sniff("a:b:c\nd:e:f") is None
    assert csv_dialect.sniff("a b c\nd e f") is None