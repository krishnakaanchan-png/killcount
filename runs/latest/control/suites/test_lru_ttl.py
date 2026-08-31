import pytest

import lru_ttl

SPEC_VIOLATIONS = [
    "get: docstring promises that reading an expired entry removes it from the "
    "cache so that len drops, but the implementation returns None while "
    "leaving the entry in _store/_order.",
]


def test_constructor_stores_capacity_and_ttl():
    c = lru_ttl.LRUCache(3, 10)
    assert c.capacity == 3
    assert c.ttl == 10.0
    assert len(c) == 0


def test_ttl_is_coerced_to_float():
    c = lru_ttl.LRUCache(1, 5)
    assert isinstance(c.ttl, float)
    assert c.ttl == 5.0


def test_capacity_one_is_allowed():
    c = lru_ttl.LRUCache(1, 1)
    assert c.capacity == 1


def test_capacity_zero_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(0, 10)


def test_negative_capacity_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(-5, 10)


def test_zero_ttl_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(2, 0)


def test_negative_ttl_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(2, -1)


def test_fractional_ttl_allowed():
    c = lru_ttl.LRUCache(2, 0.5)
    assert c.ttl == 0.5


def test_get_missing_key_returns_none():
    c = lru_ttl.LRUCache(2, 10)
    assert c.get("nope", 0) is None


def test_put_then_get_roundtrip():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 0)
    assert c.get("a", 0) == 1
    assert len(c) == 1


def test_multiple_keys_kept_within_capacity():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 1)
    c.put("c", 3, 2)
    assert len(c) == 3
    assert c.get("a", 3) == 1
    assert c.get("b", 3) == 2
    assert c.get("c", 3) == 3


def test_overwrite_replaces_value_without_growing():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 0)
    c.put("a", 2, 1)
    assert len(c) == 1
    assert c.get("a", 1) == 2


def test_overwrite_refreshes_stored_time():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 0)
    c.put("a", 2, 100)
    assert c.get("a", 105) == 2


def test_entry_alive_exactly_at_ttl_boundary():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 0)
    assert c.get("a", 10) == 1


def test_entry_expired_just_past_boundary():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 0)
    assert c.get("a", 10.5) is None


def test_entry_expired_well_past_boundary():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 0)
    assert c.get("a", 1000) is None


def test_expiry_measured_from_stored_time_not_zero():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 100)
    assert c.get("a", 108) == 1
    assert c.get("a", 111) is None


def test_eviction_removes_least_recently_inserted():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 1)
    c.put("c", 3, 2)
    assert len(c) == 2
    assert c.get("a", 3) is None
    assert c.get("b", 3) == 2
    assert c.get("c", 3) == 3


def test_get_makes_key_most_recently_used():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 1)
    assert c.get("a", 2) == 1
    c.put("c", 3, 3)
    assert len(c) == 2
    assert c.get("b", 4) is None
    assert c.get("a", 4) == 1
    assert c.get("c", 4) == 3


def test_overwrite_makes_key_most_recently_used():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 1)
    c.put("a", 9, 2)
    c.put("c", 3, 3)
    assert len(c) == 2
    assert c.get("b", 4) is None
    assert c.get("a", 4) == 9
    assert c.get("c", 4) == 3


def test_capacity_one_evicts_previous_entry():
    c = lru_ttl.LRUCache(1, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 1)
    assert len(c) == 1
    assert c.get("a", 2) is None
    assert c.get("b", 2) == 2


def test_len_never_exceeds_capacity_over_many_puts():
    c = lru_ttl.LRUCache(3, 1000)
    for i in range(20):
        c.put(i, i * i, i)
        assert len(c) <= 3
    assert len(c) == 3
    assert c.get(19, 20) == 361
    assert c.get(18, 20) == 324
    assert c.get(17, 20) == 289
    assert c.get(16, 20) is None


def test_repeated_get_keeps_key_alive_against_eviction():
    c = lru_ttl.LRUCache(2, 1000)
    c.put("keep", 1, 0)
    c.put("x", 2, 0)
    for i in range(1, 6):
        assert c.get("keep", i) == 1
        c.put("new%d" % i, i, i)
    assert c.get("keep", 10) == 1
    assert len(c) == 2


def test_values_may_be_arbitrary_objects():
    c = lru_ttl.LRUCache(2, 10)
    payload = {"k": [1, 2, 3]}
    c.put("a", payload, 0)
    assert c.get("a", 5) is payload


def test_internal_order_tracks_recency():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("c", 3, 0)
    assert c._order == ["a", "b", "c"]
    c.get("a", 1)
    assert c._order == ["b", "c", "a"]
    c.put("b", 9, 2)
    assert c._order == ["c", "a", "b"]


def test_store_holds_value_and_time_pairs():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 7, 3)
    assert c._store["a"] == (7, 3)