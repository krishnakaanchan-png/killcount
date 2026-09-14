import pytest

import pagination


@pytest.mark.parametrize("items,size,expected", [(0, 10, 1), (1, 10, 1), (10, 10, 2), (20, 10, 3), (21, 10, 3)])
def test_page_counts(items, size, expected):
    assert pagination.total_pages(items, size) == expected


@pytest.mark.parametrize("items,size", [(-1, 10), (10, 0), (10, -1)])
def test_reject_invalid_counts(items, size):
    with pytest.raises(ValueError):
        pagination.total_pages(items, size)


@pytest.mark.parametrize("page,size,total,expected", [(1, 10, 25, (0, 10)), (3, 10, 25, (20, 25)), (4, 10, 25, (25, 25))])
def test_page_slices(page, size, total, expected):
    assert pagination.page_slice(page, size, total) == expected


def test_page_windows():
    assert pagination.page_window(1, 10) == [1, 2, 3, 4, 5]
    assert pagination.page_window(9, 10) == [6, 7, 8, 9, 10]
    assert pagination.page_window(5, 10) == [3, 4, 5, 6, 7]
    assert pagination.page_window(1, 0) == []