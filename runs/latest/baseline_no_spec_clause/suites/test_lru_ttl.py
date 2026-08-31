import pytest

import lru_ttl
from lru_ttl import LRUCache


def test_module_exposes_lrucache():
    assert hasattr(lru_ttl, "LRUCache")
    assert isinstance(LRUCache, type)


def test_init_stores_capacity_and_ttl():
    c = LRUCache(3, 10)
    assert c.capacity == 3
    assert c.ttl == 10.0


def test_init_converts_ttl_to_float():
    c = LRUCache(2, 5)
    assert isinstance(c.ttl, float)


def test_init_accepts_float_ttl():
    c = LRUCache(2, 0.5)
    assert c.ttl == 0.5


def test_init_capacity_one_is_allowed():
    c = LRUCache(1, 1)
    assert c.capacity == 1
    assert len(c) == 0


def test_init_rejects_zero_capacity():
    with pytest.raises(ValueError):
        LRUCache(0, 10)


def test_init_rejects_negative_capacity():
    with pytest.raises(ValueError):
        LRUCache(-5, 10)


def test_init_rejects_zero_ttl():
    with pytest.raises(ValueError):
        LRUCache(3, 0)


def test_init_rejects_negative_ttl():
    with pytest.raises(ValueError):
        LRUCache(3, -1.5)


def test_init_capacity_checked_before_ttl():
    # Both invalid: capacity check runs first, but either way ValueError.
    with pytest.raises(ValueError):
        LRUCache(0, 0)


def test_new_cache_is_empty():
    c = LRUCache(4, 10)
    assert len(c) == 0


def test_get_missing_key_returns_none():
    c = LRUCache(2, 10)
    assert c.get("nope", now=0) is None


def test_get_missing_key_does_not_change_len():
    c = LRUCache(2, 10)
    c.put("a", 1, now=0)
    c.get("missing", now=0)
    assert len(c) == 1


def test_put_then_get_returns_value():
    c = LRUCache(2, 10)
    c.put("a", 123, now=0)
    assert c.get("a", now=0) == 123


def test_put_increases_len():
    c = LRUCache(3, 10)
    c.put("a", 1, now=0)
    assert len(c) == 1
    c.put("b", 2, now=0)
    assert len(c) == 2


def test_put_overwrite_does_not_increase_len():
    c = LRUCache(3, 10)
    c.put("a", 1, now=0)
    c.put("a", 2, now=1)
    assert len(c) == 1
    assert c.get("a", now=1) == 2


def test_put_returns_none():
    c = LRUCache(2, 10)
    assert c.put("a", 1, now=0) is None
    assert c.put("a", 2, now=1) is None


def test_none_value_can_be_stored():
    c = LRUCache(2, 10)
    c.put("a", None, now=0)
    assert len(c) == 1
    assert c.get("a", now=0) is None


def test_various_hashable_key_types():
    c = LRUCache(5, 10)
    keys = ("s", 7, (1, 2), None, True)
    for i, k in enumerate(keys):
        c.put(k, i, now=0)
    # True == 1 collides with the int key 7? No: 7 != True, so 5 distinct keys.
    assert len(c) == 5
    for i, k in enumerate(keys):
        assert c.get(k, now=0) == i


def test_entry_valid_strictly_before_expiry():
    c = LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert c.get("a", now=9.999) == 1


def test_entry_valid_exactly_at_expiry_boundary():
    c = LRUCache(2, 10)
    c.put("a", 1, now=100)
    assert c.get("a", now=110) == 1


def test_entry_expired_just_past_boundary():
    c = LRUCache(2, 10)
    c.put("a", 1, now=100)
    assert c.get("a", now=110.0001) is None


def test_expired_entry_still_counted_in_len():
    # get() on an expired entry returns None but leaves the entry in place.
    c = LRUCache(2, 5)
    c.put("a", 1, now=0)
    assert c.get("a", now=100) is None
    assert len(c) == 1


def test_expired_entry_can_be_revived_by_overwrite():
    c = LRUCache(2, 5)
    c.put("a", 1, now=0)
    assert c.get("a", now=50) is None
    c.put("a", 2, now=50)
    assert c.get("a", now=50) == 2
    assert len(c) == 1


def test_overwrite_refreshes_stored_time():
    c = LRUCache(2, 10)
    c.put("a", 1, now=0)
    c.put("a", 2, now=8)
    assert c.get("a", now=18) == 2
    assert c.get("a", now=18.5) is None


def test_get_does_not_refresh_stored_time():
    c = LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert c.get("a", now=5) == 1
    assert c.get("a", now=11) is None


def test_eviction_when_over_capacity():
    c = LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    c.put("c", 3, now=0)
    assert len(c) == 2
    assert c.get("a", now=0) is None
    assert c.get("b", now=0) == 2
    assert c.get("c", now=0) == 3


def test_get_makes_key_most_recently_used():
    c = LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    assert c.get("a", now=0) == 1  # a is now MRU, b is LRU
    c.put("c", 3, now=0)
    assert c.get("b", now=0) is None
    assert c.get("a", now=0) == 1
    assert c.get("c", now=0) == 3


def test_overwrite_makes_key_most_recently_used():
    c = LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    c.put("a", 10, now=0)  # a becomes MRU
    c.put("c", 3, now=0)
    assert c.get("b", now=0) is None
    assert c.get("a", now=0) == 10
    assert c.get("c", now=0) == 3


def test_overwrite_at_capacity_does_not_evict():
    c = LRUCache(2, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    c.put("b", 22, now=1)
    assert len(c) == 2
    assert c.get("a", now=1) == 1
    assert c.get("b", now=1) == 22


def test_failed_get_on_expired_entry_does_not_change_lru_order():
    c = LRUCache(2, 5)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    assert c.get("a", now=100) is None  # expired, no touch
    c.put("c", 3, now=100)  # evicts LRU, which is still "a"
    assert c.get("a", now=100) is None
    assert c.get("c", now=100) == 3


def test_capacity_one_evicts_previous_entry():
    c = LRUCache(1, 100)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    assert len(c) == 1
    assert c.get("a", now=0) is None
    assert c.get("b", now=0) == 2


def test_repeated_eviction_keeps_len_at_capacity():
    c = LRUCache(3, 1000)
    for i in range(20):
        c.put(i, i * i, now=0)
        assert len(c) == min(i + 1, 3)
    assert len(c) == 3
    assert c.get(19, now=0) == 361
    assert c.get(18, now=0) == 324
    assert c.get(17, now=0) == 289
    assert c.get(16, now=0) is None


def test_eviction_removes_oldest_insertion_when_no_reads():
    c = LRUCache(3, 1000)
    c.put("a", 1, now=0)
    c.put("b", 2, now=1)
    c.put("c", 3, now=2)
    c.put("d", 4, now=3)
    assert c.get("a", now=3) is None
    for key, val in (("b", 2), ("c", 3), ("d", 4)):
        assert c.get(key, now=3) == val


def test_expired_entries_still_occupy_capacity():
    c = LRUCache(2, 1)
    c.put("a", 1, now=0)
    c.put("b", 2, now=0)
    assert c.get("a", now=50) is None  # expired but retained
    assert len(c) == 2
    c.put("c", 3, now=50)
    assert len(c) == 2


def test_mixed_workload_sequence():
    c = LRUCache(3, 10)
    c.put("x", 1, now=0)
    c.put("y", 2, now=1)
    c.put("z", 3, now=2)
    assert len(c) == 3
    assert c.get("x", now=3) == 1  # order: y, z, x
    c.put("w", 4, now=4)  # evicts y
    assert c.get("y", now=4) is None
    assert c.get("z", now=4) == 3
    assert c.get("x", now=4) == 1
    assert c.get("w", now=4) == 4
    assert len(c) == 3
    # x stored at 0 with ttl 10 -> expires after now=10
    assert c.get("x", now=10) == 1
    assert c.get("x", now=10.5) is None


def test_len_is_integer():
    c = LRUCache(2, 10)
    c.put("a", 1, now=0)
    assert isinstance(len(c), int)


def test_float_now_values_work():
    c = LRUCache(2, 2.5)
    c.put("a", 1, now=1.25)
    assert c.get("a", now=3.75) == 1
    assert c.get("a", now=3.76) is None


def test_negative_now_values_work():
    c = LRUCache(2, 5)
    c.put("a", 1, now=-10)
    assert c.get("a", now=-6) == 1
    assert c.get("a", now=-5) == 1
    assert c.get("a", now=-4) is None


def test_independent_cache_instances():
    a = LRUCache(1, 10)
    b = LRUCache(1, 10)
    a.put("k", "va", now=0)
    b.put("k", "vb", now=0)
    assert a.get("k", now=0) == "va"
    assert b.get("k", now=0) == "vb"
    assert len(a) == 1 and len(b) == 1