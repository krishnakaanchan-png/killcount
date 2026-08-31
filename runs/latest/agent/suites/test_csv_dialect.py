import csv_dialect

SPEC_VIOLATIONS = []


def test_candidates_tuple():
    assert csv_dialect._CANDIDATES == (",", "\t", ";", "|")


def test_split_plain():
    assert csv_dialect._split("a,b,c", ",", '"') == ["a", "b", "c"]


def test_split_empty_line():
    assert csv_dialect._split("", ",", '"') == [""]


def test_split_trailing_and_leading_empty_fields():
    assert csv_dialect._split(",a,", ",", '"') == ["", "a", ""]


def test_split_quoted_delimiter_is_protected():
    assert csv_dialect._split('a,"b,c",d', ",", '"') == ["a", "b,c", "d"]


def test_split_doubled_quote_becomes_literal():
    assert csv_dialect._split('"a""b",c', ",", '"') == ['a"b', "c"]


def test_split_doubled_quote_then_delimiter_inside_quotes():
    assert csv_dialect._split('"a""b,c"', ",", '"') == ['a"b,c']


def test_split_doubled_quote_at_end_of_line():
    # the escaped quote is the last thing on the line: the lookahead must
    # still see line[i + 1]
    assert csv_dialect._split('"a""', ",", '"') == ['a"']


def test_split_doubled_quote_at_end_before_delimiter():
    assert csv_dialect._split('"a"",', ",", '"') == ['a",']


def test_split_quote_ends_field_mid_line():
    assert csv_dialect._split('a"b,c"d', ",", '"') == ["ab,cd"]


def test_split_unterminated_quote():
    assert csv_dialect._split('a,"b', ",", '"') == ["a", "b"]


def test_split_quote_at_very_end_of_line():
    assert csv_dialect._split('"a"', ",", '"') == ["a"]


def test_split_custom_quote_character():
    assert csv_dialect._split("a;'b;c'", ";", "'") == ["a", "b;c"]
    assert csv_dialect._split('a;"b;c"', ";", "'") == ["a", '"b', 'c"']


def test_split_other_delimiter_is_ordinary_text():
    assert csv_dialect._split("a;b\tc", ";", '"') == ["a", "b\tc"]


def test_sniff_comma():
    assert csv_dialect.sniff("a,b,c\nd,e,f") == ","


def test_sniff_tab():
    assert csv_dialect.sniff("a\tb\tc\nd\te\tf") == "\t"


def test_sniff_semicolon():
    assert csv_dialect.sniff("a;b;c\nd;e;f") == ";"


def test_sniff_pipe():
    assert csv_dialect.sniff("a|b|c\nd|e|f") == "|"


def test_sniff_empty_sample():
    assert csv_dialect.sniff("") is None


def test_sniff_blank_only_sample():
    assert csv_dialect.sniff("\n   \n\t\n") is None


def test_sniff_no_delimiter_present():
    assert csv_dialect.sniff("abc\ndef") is None


def test_sniff_single_field_rejected_even_if_consistent():
    assert csv_dialect.sniff("hello\nworld\n") is None


def test_sniff_inconsistent_field_counts_rejected():
    assert csv_dialect.sniff("a,b\na,b,c") is None


def test_sniff_blank_lines_are_skipped():
    assert csv_dialect.sniff("a,b\n\na,b\n") == ","


def test_sniff_whitespace_only_lines_are_skipped():
    assert csv_dialect.sniff("a,b\n   \na,b") == ","


def test_sniff_highest_count_wins_over_earlier_candidate():
    assert csv_dialect.sniff("a,b;c;d\ne,f;g;h") == ";"


def test_sniff_later_candidate_wins_when_count_higher():
    assert csv_dialect.sniff("a\tb\tc,d\ne\tf\tg,h") == "\t"


def test_sniff_tie_goes_to_first_candidate():
    assert csv_dialect.sniff("a,b;c\nd,e;f") == ","


def test_sniff_tie_pipe_versus_semicolon():
    assert csv_dialect.sniff("a;b|c\nd;e|f") == ";"


def test_sniff_skips_inconsistent_candidate_and_keeps_looking():
    # comma is inconsistent (2 fields then 1), semicolon is consistent:
    # an inconsistent candidate must not abort the search
    assert csv_dialect.sniff("a,b;c\nd;e") == ";"


def test_sniff_first_two_candidates_inconsistent_pipe_wins():
    assert csv_dialect.sniff("a,b\tc|d\ne|f") == "|"


def test_sniff_quotes_hide_delimiters():
    assert csv_dialect.sniff('"a,b",c\nd,e') == ","


def test_sniff_quotes_hide_delimiters_making_others_fail():
    assert csv_dialect.sniff('"a;b";c\nd;e') == ";"


def test_sniff_custom_quote_argument():
    assert csv_dialect.sniff("'a;b';c\nd;e", quote="'") == ";"


def test_sniff_custom_quote_argument_changes_outcome():
    assert csv_dialect.sniff("'a;b';c\nd;e") is None


def test_sniff_default_quote_is_double_quote():
    assert csv_dialect.sniff('"a|b"|c\nd|e') == "|"


def test_sniff_single_line_sample():
    assert csv_dialect.sniff("a,b,c") == ","


def test_sniff_returns_none_when_only_one_line_has_delimiter():
    assert csv_dialect.sniff("a,b\ncd") is None