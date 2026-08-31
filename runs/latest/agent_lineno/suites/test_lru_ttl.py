import pytest

import lru_ttl

SPEC_VIOLATIONS = [
    "get: docstring promises reading an expired entry removes it from the cache "
    "so len drops, but the implementation returns None without deleting the "
    "entry, so len is unchanged.",
]


def test_capacity_zero_rejected():
    with pytest.raises(ValueError, match="capacity must be at least 1"):
        lru_ttl.LRUCache(0, 10)


def test_capacity_negative_rejected():
    with pytest.raises(ValueError) as info:
        lru_ttl.LRUCache(-3, 10)
    assert str(info.value) == "capacity must be at least 1"


def test_capacity_one_is_allowed():
    c = lru_ttl.LRUCache(1, 10)
    assert c.capacity == 1
    c.put("a", 1, 0)
    assert c.get("a", 0) == 1
    assert len(c) == 1


def test_ttl_zero_rejected():
    with pytest.raises(ValueError) as info:
        lru_ttl.LRUCache(2, 0)
    assert str(info.value) == "ttl must be positive"


def test_ttl_negative_rejected():
    with pytest.raises(ValueError, match="ttl must be positive"):
        lru_ttl.LRUCache(2, -1)


def test_bad_capacity_message_is_not_the_ttl_message():
    with pytest.raises(ValueError) as info:
        lru_ttl.LRUCache(0, 5)
    assert "ttl" not in str(info.value)
    assert "capacity" in str(info.value)


def test_bad_ttl_message_is_not_the_capacity_message():
    with pytest.raises(ValueError) as info:
        lru_ttl.LRUCache(5, 0)
    assert "capacity" not in str(info.value)
    assert "ttl" in str(info.value)


def test_ttl_smallest_positive_allowed():
    c = lru_ttl.LRUCache(2, 1)
    assert c.ttl == 1.0
    assert isinstance(c.ttl, float)


def test_new_cache_is_empty():
    c = lru_ttl.LRUCache(3, 5)
    assert len(c) == 0
    assert c.get("missing", 0) is None


def test_get_absent_key_returns_exactly_none():
    c = lru_ttl.LRUCache(3, 5)
    c.put("a", "va", 0)
    result = c.get("b", 0)
    assert result is None
    assert not isinstance(result, bool)
    assert len(c) == 1
    assert c._order == ["a"]


def test_get_expired_key_returns_exactly_none():
    c = lru_ttl.LRUCache(3, 5)
    c.put("a", "va", 0)
    c.put("b", "vb", 0)
    result = c.get("a", 100)
    assert result is None
    assert not isinstance(result, bool)
    assert c._order == ["a", "b"]


def test_put_then_get_returns_value_not_timestamp():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 11, 7)
    assert c.get("a", 7) == 11
    assert c.get("a", 8) == 11


def test_len_tracks_distinct_keys():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, 0)
    assert len(c) == 1
    c.put("b", 2, 0)
    assert len(c) == 2
    c.put("c", 3, 0)
    assert len(c) == 3


def test_expiry_boundary_exactly_at_ttl_is_a_hit():
    c = lru_ttl.LRUCache(3, 10)
    c.put("a", "va", 0)
    assert c.get("a", 10) == "va"
    assert c.get("a", 9.999) == "va"


def test_expiry_just_past_ttl_is_a_miss():
    c = lru_ttl.LRUCache(3, 10)
    c.put("a", "va", 0)
    assert c.get("a", 10.0001) is None
    assert c.get("a", 1000) is None


def test_expiry_is_relative_to_stored_time():
    c = lru_ttl.LRUCache(3, 10)
    c.put("a", "va", 100)
    assert c.get("a", 110) == "va"
    assert c.get("a", 110.5) is None


def test_filling_to_capacity_does_not_evict():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("c", 3, 0)
    assert len(c) == 3
    assert c.get("a", 0) == 1
    assert c.get("b", 0) == 2
    assert c.get("c", 0) == 3


def test_exceeding_capacity_evicts_least_recently_used():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("c", 3, 0)
    assert len(c) == 2
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 2
    assert c.get("c", 0) == 3
    assert "a" not in c._store
    assert "a" not in c._order


def test_only_one_entry_evicted_per_insert():
    c = lru_ttl.LRUCache(3, 100)
    for i, k in enumerate("abcd"):
        c.put(k, i, 0)
    assert len(c) == 3
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 1
    assert c.get("c", 0) == 2
    assert c.get("d", 0) == 3


def test_successful_get_makes_key_most_recently_used():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    assert c.get("a", 0) == 1
    c.put("c", 3, 0)
    assert c.get("b", 0) is None
    assert c.get("a", 0) == 1
    assert c.get("c", 0) == 3


def test_get_ordering_effect_visible_in_order_list():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("c", 3, 0)
    assert c._order == ["a", "b", "c"]
    c.get("a", 0)
    assert c._order == ["b", "c", "a"]


def test_put_appends_new_key_at_most_recent_end():
    c = lru_ttl.LRUCache(3, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    assert c._order == ["a", "b"]


def test_overwrite_replaces_value_without_growing():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("a", 99, 0)
    assert len(c) == 1
    assert c.get("a", 0) == 99
    assert c._order == ["a"]


def test_overwrite_refreshes_stored_time():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", 1, 0)
    c.put("a", 2, 8)
    assert c.get("a", 18) == 2
    assert c.get("a", 18.5) is None


def test_overwrite_makes_key_most_recently_used():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("a", 3, 0)
    assert c._order == ["b", "a"]
    c.put("c", 4, 0)
    assert c.get("b", 0) is None
    assert c.get("a", 0) == 3
    assert c.get("c", 0) == 4


def test_overwrite_does_not_evict_at_capacity():
    c = lru_ttl.LRUCache(2, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    c.put("b", 3, 5)
    assert len(c) == 2
    assert c.get("a", 0) == 1
    assert c.get("b", 0) == 3


def test_reinsert_after_expiry_without_read():
    c = lru_ttl.LRUCache(2, 5)
    c.put("a", 1, 0)
    assert c.get("a", 6) is None
    c.put("a", 2, 6)
    assert len(c) == 1
    assert c.get("a", 6) == 2


def test_expired_entry_still_participates_in_eviction():
    c = lru_ttl.LRUCache(2, 5)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    assert c.get("a", 100) is None
    c.put("c", 3, 100)
    assert len(c) == 2
    assert c.get("c", 100) == 3


def test_capacity_one_evicts_previous_key():
    c = lru_ttl.LRUCache(1, 100)
    c.put("a", 1, 0)
    c.put("b", 2, 0)
    assert len(c) == 1
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 2


def test_values_can_be_none_and_falsy():
    c = lru_ttl.LRUCache(2, 10)
    c.put("a", None, 0)
    c.put("b", 0, 0)
    assert c.get("a", 0) is None
    assert c.get("b", 0) == 0
    assert len(c) == 2