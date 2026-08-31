"""Tests for lru_ttl.LRUCache."""

import pytest

import lru_ttl


SPEC_VIOLATIONS = [
    "get: docstring promises that reading an expired entry removes it from the "
    "cache so that len drops, but the implementation returns None without "
    "deleting the entry from _store/_order, so len is unchanged.",
]


# ---------------------------------------------------------------- construction


def test_constructor_stores_capacity_and_ttl():
    c = lru_ttl.LRUCache(3, 10)
    assert c.capacity == 3
    assert c.ttl == 10.0


def test_constructor_converts_ttl_to_float():
    c = lru_ttl.LRUCache(1, 5)
    assert isinstance(c.ttl, float)


def test_constructor_accepts_float_ttl():
    c = lru_ttl.LRUCache(2, 0.25)
    assert c.ttl == pytest.approx(0.25)


def test_constructor_rejects_zero_capacity():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(0, 1)


def test_constructor_rejects_negative_capacity():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(-5, 1)


def test_constructor_rejects_zero_ttl():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(1, 0)


def test_constructor_rejects_negative_ttl():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(1, -0.5)


def test_constructor_error_messages():
    with pytest.raises(ValueError, match="capacity must be at least 1"):
        lru_ttl.LRUCache(0, 1)
    with pytest.raises(ValueError, match="ttl must be positive"):
        lru_ttl.LRUCache(1, 0)


def test_new_cache_is_empty():
    c = lru_ttl.LRUCache(4, 10)
    assert len(c) == 0


# ------------------------------------------------------------- basic put / get


def test_put_then_get_returns_value():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert c.get("a", now=0) == 1


def test_get_missing_key_returns_none():
    c = lru_ttl.LRUCache(2, 10)
    assert c.get("nope", now=0) is None


def test_get_missing_key_on_nonempty_cache():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert c.get("b", now=0) is None
    assert len(c) == 1


def test_put_increases_len():
    c = lru_ttl.LRUCache(3, 10)
    assert len(c) == 0
    c.put("a", 1, now=0)
    assert len(c) == 1
    c.put("b", 2, now=0)
    assert len(c) == 2


def test_put_none_value_is_stored():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", None, now=0)
    assert len(c) == 1
    assert c.get("a", now=1) is None


def test_various_key_types():
    c = lru_ttl.LRUCache(5, 10)
    c.put(1, "int", now=0)
    c.put("1", "str", now=0)
    c.put((1, 2), "tuple", now=0)
    assert c.get(1, now=0) == "int"
    assert c.get("1", now=0) == "str"
    assert c.get((1, 2), now=0) == "tuple"
    assert len(c) == 3


# ---------------------------------------------------------------- overwriting


def test_overwrite_replaces_value_without_growing():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=0)
    c.put("a", 2, now=1)
    assert c.get("a", now=1) == 2
    assert len(c) == 1


def test_overwrite_refreshes_stored_time():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=0)
    c.put("a", 2, now=8)
    # would have expired at now=11 with the original stored time
    assert c.get("a", now=18) == 2


def test_overwrite_makes_key_most_recently_used():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    c.put("a", 10, now=1)  # a becomes MRU
    c.put("c", 3, now=2)  # evicts b
    assert c.get("b", now=2) is None
    assert c.get("a", now=2) == 10
    assert c.get("c", now=2) == 3


# ------------------------------------------------------------------- expiry


def test_get_before_ttl_returns_value():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert c.get("a", now=9.99) == 1


def test_get_exactly_at_ttl_boundary_is_still_live():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert c.get("a", now=10) == 1


def test_get_just_past_ttl_boundary_is_expired():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert c.get("a", now=10.0001) is None


def test_get_well_past_ttl_is_expired():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=5)
    assert c.get("a", now=1000) is None


def test_expiry_is_relative_to_stored_time():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, now=100)
    assert c.get("a", now=110) == 1
    assert c.get("a", now=111) is None


def test_repeated_reads_of_expired_entry_return_none():
    c = lru_ttl.LRUCache(2, 5)
    c.put("a", 1, now=0)
    assert c.get("a", now=6) is None
    assert c.get("a", now=7) is None


def test_expired_entry_can_be_revived_by_put():
    c = lru_ttl.LRUCache(2, 5)
    c.put("a", 1, now=0)
    assert c.get("a", now=100) is None
    c.put("a", 2, now=100)
    assert c.get("a", now=101) == 2
    assert len(c) == 1


def test_entries_expire_independently():
    c = lru_ttl.LRUCache(3, 10)
    c.put("a", 1, now=0)
    c.put("b", 2, now=5)
    assert c.get("a", now=11) is None
    assert c.get("b", now=11) == 2


# ------------------------------------------------------------- LRU eviction


def test_eviction_when_over_capacity():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    c.put("c", 3, now=0)
    assert len(c) == 2
    assert c.get("a", now=0) is None
    assert c.get("b", now=0) == 2
    assert c.get("c", now=0) == 3


def test_get_refreshes_recency_and_protects_from_eviction():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    assert c.get("a", now=1) == 1  # a becomes MRU
    c.put("c", 3, now=2)  # evicts b
    assert c.get("b", now=2) is None
    assert c.get("a", now=2) == 1
    assert c.get("c", now=2) == 3


def test_len_never_exceeds_capacity():
    c = lru_ttl.LRUCache(3, 100)
    for i in range(20):
        c.put(i, i * i, now=0)
        assert len(c) <= 3
    assert len(c) == 3


def test_only_most_recent_keys_survive_sequential_puts():
    c = lru_ttl.LRUCache(3, 100)
    for i in range(10):
        c.put(i, i, now=0)
    for i in range(7):
        assert c.get(i, now=0) is None
    for i in (7, 8, 9):
        assert c.get(i, now=0) == i


def test_capacity_one_evicts_previous_entry():
    c = lru_ttl.LRUCache(1, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    assert len(c) == 1
    assert c.get("a", now=0) is None
    assert c.get("b", now=0) == 2


def test_capacity_one_overwrite_does_not_evict_itself():
    c = lru_ttl.LRUCache(1, 100)
    c.put("a", 1, now=0)
    c.put("a", 2, now=1)
    assert len(c) == 1
    assert c.get("a", now=1) == 2


def test_eviction_order_follows_access_pattern():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    c.put("c", 3, now=0)
    c.get("a", now=0)   # order: b, c, a
    c.get("b", now=0)   # order: c, a, b
    c.put("d", 4, now=0)  # evicts c
    assert c.get("c", now=0) is None
    assert c.get("a", now=0) == 1
    assert c.get("b", now=0) == 2
    assert c.get("d", now=0) == 4


# ---------------------------------------------------------- internal invariants


def test_order_list_matches_store_keys():
    c = lru_ttl.LRUCache(3, 100)
    for i in range(6):
        c.put(i, i, now=0)
    c.get(4, now=0)
    assert sorted(c._order) == sorted(c._store.keys())
    assert len(c._order) == len(c)


def test_order_list_has_no_duplicates_after_overwrite():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, now=0)
    c.put("a", 2, now=1)
    c.put("a", 3, now=2)
    assert c._order.count("a") == 1
    assert len(c) == 1


def test_stored_tuple_holds_value_and_time():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", "v", now=3)
    assert c._store["a"] == ("v", 3)


def test_failed_get_does_not_reorder():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    assert c.get("missing", now=0) is None
    c.put("c", 3, now=0)  # a is still LRU and gets evicted
    assert c.get("a", now=0) is None
    assert c.get("b", now=0) == 2