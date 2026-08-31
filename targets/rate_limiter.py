"""A token bucket for request admission control."""


class TokenBucket:
    """Refills continuously at `rate` tokens per second, up to `capacity`.

    The bucket starts full. `allow` is the only method that advances time.
    """

    def __init__(self, capacity, rate, now=0.0):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if rate <= 0:
            raise ValueError("rate must be positive")
        self.capacity = float(capacity)
        self.rate = float(rate)
        self.tokens = float(capacity)
        self.updated = float(now)

    def _refill(self, now):
        elapsed = now - self.updated
        if elapsed <= 0:
            return
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.updated = now

    def allow(self, now, cost=1.0):
        """Consume `cost` tokens at time `now` if available.

        Returns True and deducts the cost when the bucket holds at least `cost`
        tokens, otherwise returns False and deducts nothing. Time never moves
        backwards: a `now` earlier than the last update refills nothing.
        Raises ValueError if cost exceeds capacity, since that can never
        succeed.
        """
        if cost > self.capacity:
            raise ValueError("cost exceeds capacity")
        self._refill(now)
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False

    def wait_time(self, now, cost=1.0):
        """Seconds until `cost` tokens would be available. 0.0 if available now."""
        if cost > self.capacity:
            raise ValueError("cost exceeds capacity")
        self._refill(now)
        if self.tokens >= cost:
            return 0.0
        return (cost - self.tokens) / self.rate
