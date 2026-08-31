"""Tests for csv_dialect."""

import csv_dialect

SPEC_VIOLATIONS = []

Q = '"'


# --- _split -----------------------------------------------------------------

def test_split_plain_fields():
    assert csv_dialect._split("a,b,c", ",", Q) == ["a", "b", "c"]


def test_split_no_delimiter_present():
    assert csv_dialect._split("abc", ",", Q) == ["abc"]


def test_split_empty_line_yields_one_empty_field():
    assert csv_dialect._split("", ",", Q) == [""]


def test_split_empty_fields():
    assert csv_dialect._split(",,", ",", Q) == ["", "", ""]


def test_split_trailing_delimiter():
    assert csv_dialect._split("a,", ",", Q) == ["a", ""]


def test_split_leading_delimiter():
    assert csv_dialect._split(",a", ",", Q) == ["", "a"]


def test_split_quoted_field_hides_delimiter():
    assert csv_dialect._split('a,"b,c",d', ",", Q) == ["a", "b,c", "d"]


def test_split_quotes_are_stripped():
    assert csv_dialect._split('"a","b"', ",", Q) == ["a", "b"]


def test_split_quote_at_end_of_line_closes_field():
    assert csv_dialect._split('a,"b"', ",", Q) == ["a", "b"]


def test_split_doubled_quote_is_literal_quote():
    assert csv_dialect._split('"a""b",c', ",", Q) == ['a"b', "c"]


def test_split_doubled_quote_then_close_then_delim():
    assert csv_dialect._split('"a""",b', ",", Q) == ['a"', "b"]


def test_split_doubled_quote_at_end_of_line():
    # exercises the i + 1 < len(line) boundary
    assert csv_dialect._split('"a""', ",", Q) == ['a"']


def test_split_unterminated_quote_swallows_rest_of_line():
    assert csv_dialect._split('a,"b,c', ",", Q) == ["a", "b,c"]


def test_split_mid_field_quotes_removed():
    assert csv_dialect._split('a"b"c', ",", Q) == ["abc"]


def test_split_other_candidate_delimiters_are_literal():
    assert csv_dialect._split("a;b|c\td", ",", Q) == ["a;b|c\td"]


def test_split_tab_delimiter():
    assert csv_dialect._split("a\tb\tc", "\t", Q) == ["a", "b", "c"]


def test_split_custom_quote_character():
    assert csv_dialect._split("a,'b,c'", ",", "'") == ["a", "b,c"]


def test_split_default_quote_is_literal_under_custom_quote():
    assert csv_dialect._split('a,"b,c"', ",", "'") == ["a", '"b', 'c"']


# --- sniff ------------------------------------------------------------------

def test_candidates_are_comma_tab_semicolon_pipe():
    assert set(csv_dialect._CANDIDATES) == {",", "\t", ";", "|"}


def test_sniff_comma():
    assert csv_dialect.sniff("a,b,c\nd,e,f") == ","


def test_sniff_tab():
    assert csv_dialect.sniff("a\tb\tc\nd\te\tf") == "\t"


def test_sniff_semicolon():
    assert csv_dialect.sniff("a;b;c\nd;e;f") == ";"


def test_sniff_pipe():
    assert csv_dialect.sniff("a|b\nc|d") == "|"


def test_sniff_single_line_sample():
    assert csv_dialect.sniff("a;b;c") == ";"


def test_sniff_empty_sample_returns_none():
    assert csv_dialect.sniff("") is None


def test_sniff_blank_and_whitespace_only_sample_returns_none():
    assert csv_dialect.sniff("\n   \n\t\n") is None


def test_sniff_no_delimiter_returns_none():
    assert csv_dialect.sniff("abc\ndef") is None


def test_sniff_inconsistent_field_counts_returns_none():
    assert csv_dialect.sniff("a,b\na,b,c") is None


def test_sniff_ignores_blank_lines():
    assert csv_dialect.sniff("a,b\n\n   \nc,d") == ","


def test_sniff_handles_crlf_line_endings():
    assert csv_dialect.sniff("a,b\r\nc,d\r\n") == ","


def test_sniff_prefers_higher_field_count():
    # comma yields 2 fields per line, semicolon yields 3
    assert csv_dialect.sniff("a,b;c;d\ne,f;g;h") == ";"


def test_sniff_prefers_higher_field_count_regardless_of_candidate_order():
    # pipe yields 3 fields per line, comma only 2
    assert csv_dialect.sniff("a,b|c|d\ne,f|g|h") == "|"


def test_sniff_tie_keeps_first_candidate():
    # both comma and semicolon give 2 fields on every line
    assert csv_dialect.sniff("a,b;c\nd,e;f") == ","


def test_sniff_tie_between_tab_and_pipe_keeps_tab():
    assert csv_dialect.sniff("a\tb|c\nd\te|f") == "\t"


def test_sniff_quoted_delimiters_do_not_count():
    assert csv_dialect.sniff('a,"b,c"\nd,e') == ","


def test_sniff_quote_makes_candidate_inconsistent():
    # without quote handling comma would look consistent at 3 fields
    assert csv_dialect.sniff('"a,b",c\nd,e,f') is None


def test_sniff_custom_quote_character():
    assert csv_dialect.sniff("a;'b;c'\nd;e", quote="'") == ";"


def test_sniff_default_quote_argument_is_double_quote():
    sample = 'a;"b;c"\nd;e'
    assert csv_dialect.sniff(sample) == csv_dialect.sniff(sample, quote='"') == ";"


def test_sniff_rejects_delimiter_that_gives_one_field_everywhere():
    # semicolon appears nowhere; comma is the only real delimiter
    assert csv_dialect.sniff("a,b\nc,d") == ","