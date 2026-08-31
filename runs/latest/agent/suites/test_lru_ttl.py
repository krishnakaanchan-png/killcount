import pytest

import lru_ttl

SPEC_VIOLATIONS = [
    "get: docstring promises that reading an expired entry removes it from the "
    "cache so that len drops, but the implementation returns None without "
    "deleting the entry or its order slot, so len is unchanged.",
]


def make(capacity=2, ttl=10):
    return lru_ttl.LRUCache(capacity, ttl)


# ---------------------------------------------------------------- constructor

def test_capacity_zero_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(0, 10)


def test_capacity_negative_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(-1, 10)


def test_capacity_one_accepted():
    c = lru_ttl.LRUCache(1, 10)
    assert c.capacity == 1
    assert len(c) == 0


def test_capacity_two_accepted_and_stored():
    c = lru_ttl.LRUCache(2, 10)
    assert c.capacity == 2


def test_ttl_zero_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(2, 0)


def test_ttl_negative_rejected():
    with pytest.raises(ValueError):
        lru_ttl.LRUCache(2, -0.5)


def test_ttl_one_accepted():
    c = lru_ttl.LRUCache(1, 1)
    assert c.ttl == 1.0


def test_ttl_coerced_to_float():
    c = lru_ttl.LRUCache(3, 7)
    assert isinstance(c.ttl, float)
    assert c.ttl == 7.0


def test_capacity_error_message():
    with pytest.raises(ValueError, match="capacity"):
        lru_ttl.LRUCache(0, 1)


def test_ttl_error_message():
    with pytest.raises(ValueError, match="ttl"):
        lru_ttl.LRUCache(1, 0)


# ------------------------------------------------------------------ basic get

def test_get_missing_key_returns_none():
    c = make()
    assert c.get("nope", 0) is None


def test_get_missing_key_does_not_create_entry():
    c = make()
    c.get("nope", 0)
    assert len(c) == 0


def test_put_then_get_returns_value():
    c = make()
    c.put("a", 1, 0)
    assert c.get("a", 0) == 1


def test_get_well_within_ttl():
    c = make(2, 10)
    c.put("a", "v", 0)
    assert c.get("a", 5) == "v"


def test_get_exactly_at_expiry_boundary_still_live():
    c = make(2, 10)
    c.put("a", "v", 0)
    assert c.get("a", 10) == "v"


def test_get_just_past_expiry_boundary_is_none():
    c = make(2, 10)
    c.put("a", "v", 0)
    assert c.get("a", 10.5) is None


def test_get_far_past_expiry_is_none():
    c = make(2, 10)
    c.put("a", "v", 0)
    assert c.get("a", 1000) is None


def test_expiry_measured_from_stored_time():
    c = make(2, 10)
    c.put("a", "v", 100)
    assert c.get("a", 110) == "v"
    assert c.get("a", 110.5) is None


def test_get_value_can_be_none_valued_entry():
    c = make()
    c.put("a", None, 0)
    assert c.get("a", 0) is None
    assert len(c) == 1


# ------------------------------------------------------------------ basic put

def test_len_grows_with_puts():
    c = make(3, 10)
    assert len(c) == 0
    c.put("a", 1, 0)
    assert len(c) == 1
    c.put("b", 2, 0)
    assert len(c) == 2
    c.put("c", 3, 0)
    assert len(c) == 3


def test_put_at_capacity_does_not_evict():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    assert len(c) == 2
    assert c.get("a", 0) == 1
    assert c.get("b", 0) == 2


def test_overwrite_does_not_change_len():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("a", 2, 0)
    assert len(c) == 1
    assert c.get("a", 0) == 2


def test_overwrite_refreshes_stored_time():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("a", 2, 8)
    assert c.get("a", 18) == 2
    assert c.get("a", 18.5) is None


def test_overwrite_makes_key_most_recently_used():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("a", 11, 0)
    c.put("c", 3, 0)
    assert c.get("b", 0) is None
    assert c.get("a", 0) == 11
    assert c.get("c", 0) == 3
    assert len(c) == 2


def test_put_after_expiry_revives_key():
    c = make(2, 10)
    c.put("a", 1, 0)
    assert c.get("a", 100) is None
    c.put("a", 2, 100)
    assert c.get("a", 100) == 2
    assert len(c) == 1


# ------------------------------------------------------------------- eviction

def test_eviction_drops_least_recently_used():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("c", 3, 0)
    assert len(c) == 2
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 2
    assert c.get("c", 0) == 3


def test_eviction_with_capacity_one():
    c = make(1, 10)
    c.put("a", 1, 0)
    assert len(c) == 1
    c.put("b", 2, 0)
    assert len(c) == 1
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 2


def test_eviction_only_removes_one_per_put():
    c = make(3, 10)
    for i, k in enumerate("abcd"):
        c.put(k, i, 0)
    assert len(c) == 3
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 1
    assert c.get("c", 0) == 2
    assert c.get("d", 0) == 3


def test_successful_get_promotes_key():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    assert c.get("a", 0) == 1
    c.put("c", 3, 0)
    assert c.get("b", 0) is None
    assert c.get("a", 0) == 1
    assert c.get("c", 0) == 3


def test_repeated_gets_keep_promoting():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.get("a", 0)
    c.get("b", 0)
    c.put("c", 3, 0)
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 2


def test_expired_get_does_not_promote():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 1)
    assert c.get("a", 100) is None
    c.put("c", 3, 2)
    # "a" was the least recently used and must be the one evicted
    assert c.get("b", 2) == 2
    assert c.get("c", 2) == 3


def test_missing_get_does_not_disturb_order():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    assert c.get("zzz", 0) is None
    c.put("c", 3, 0)
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 2
    assert c.get("c", 0) == 3


def test_evicted_key_can_be_reinserted():
    c = make(2, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("c", 3, 0)
    c.put("a", 9, 0)
    assert c.get("a", 0) == 9
    assert c.get("b", 0) is None
    assert len(c) == 2


def test_internal_order_matches_recency():
    c = make(3, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("c", 3, 0)
    assert c._order == ["a", "b", "c"]
    c.get("a", 0)
    assert c._order == ["b", "c", "a"]
    c.put("b", 22, 0)
    assert c._order == ["c", "a", "b"]
    c.put("d", 4, 0)
    assert c._order == ["a", "b", "d"]
    assert set(c._store) == {"a", "b", "d"}


def test_touch_keeps_order_length_stable():
    c = make(3, 10)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c._touch("a")
    assert c._order == ["b", "a"]
    assert len(c) == 2


def test_store_holds_value_and_time():
    c = make(2, 10)
    c.put("a", "v", 4)
    assert c._store["a"] == ("v", 4)


def test_ttl_applies_per_entry_stored_time():
    c = make(3, 5)
    c.put("a", 1, 0)
    c.put("b", 2, 10)
    assert c.get("a", 6) is None
    assert c.get("b", 15) == 2
    assert c.get("b", 15.1) is None