import pagination


def test_exact_multiple_needs_no_extra_page():
    assert pagination.total_pages(20, 10) == 2
    assert pagination.total_pages(10, 10) == 1


def test_empty_collection_has_one_page():
    assert pagination.total_pages(0, 10) == 1