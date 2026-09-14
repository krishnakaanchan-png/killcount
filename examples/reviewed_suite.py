import pytest

import pagination


SPEC_VIOLATIONS = ["total_pages: exact multiples require ceiling division; the implementation adds an extra page"]


@pytest.mark.parametrize("items,size,expected", [(0, 10, 1), (1, 10, 1), (9, 10, 1), (11, 10, 2), (21, 10, 3)])
def test_undisputed_page_counts(items, size, expected):
    assert pagination.total_pages(items, size) == expected


@pytest.mark.parametrize("items,size", [(-1, 10), (10, 0), (10, -1)])
def test_reject_invalid_counts(items, size):
    with pytest.raises(ValueError):
        pagination.total_pages(items, size)


@pytest.mark.parametrize("page,size,total,expected", [(1, 10, 25, (0, 10)), (3, 10, 25, (20, 25)),
                                                    (4, 10, 25, (25, 25)), (1, 10, 0, (0, 0)), (2, 10, 20, (10, 20))])
def test_page_slices(page, size, total, expected):
    assert pagination.page_slice(page, size, total) == expected


def test_invalid_page():
    with pytest.raises(ValueError):
        pagination.page_slice(0, 10, 25)


@pytest.mark.parametrize("current,total,width,expected", [(1, 10, 5, [1, 2, 3, 4, 5]),
    (9, 10, 5, [6, 7, 8, 9, 10]), (5, 10, 5, [3, 4, 5, 6, 7]), (1, 0, 5, []),
    (1, 2, 5, [1, 2]), (4, 10, 1, [4]), (5, 10, 4, [3, 4, 5, 6])])
def test_page_windows(current, total, width, expected):
    assert pagination.page_window(current, total, width) == expected