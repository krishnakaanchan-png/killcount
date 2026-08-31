"""A fixed-size LRU cache with per-entry time-to-live."""


class LRUCache:
    """Least-recently-used cache holding at most `capacity` live entries."""

    def __init__(self, capacity, ttl):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        if ttl <= 0:
            raise ValueError("ttl must be positive")
        self.capacity = capacity
        self.ttl = float(ttl)
        self._store = {}
        self._order = []

    def _touch(self, key):
        self._order.remove(key)
        self._order.append(key)

    def get(self, key, now):
        """Return the value for `key`, or None if absent or expired.

        An entry expires once `now` is strictly greater than its stored time
        plus the ttl. Reading an expired entry removes it from the cache, so
        `len` drops. A successful read makes the key most recently used.
        """
        if key not in self._store:
            return None
        value, stored = self._store[key]
        if now > stored + self.ttl:
            del self._store[key]
            self._order.remove(key)
            return None
        self._touch(key)
        return value

    def put(self, key, value, now):
        """Insert or overwrite `key`, evicting the least recently used entry
        when the cache is over capacity. Overwriting refreshes the stored time
        and makes the key most recently used.
        """
        if key in self._store:
            self._store[key] = (value, now)
            self._touch(key)
            return
        self._store[key] = (value, now)
        self._order.append(key)
        while len(self._order) > self.capacity:
            oldest = self._order.pop(0)
            del self._store[oldest]

    def __len__(self):
        return len(self._store)
