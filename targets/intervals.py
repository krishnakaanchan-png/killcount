"""Interval overlap queries over a sorted list of closed intervals."""


class IntervalIndex:
    """Holds closed intervals [lo, hi] and answers overlap queries."""

    def __init__(self, intervals=()):
        self._items = []
        for lo, hi in intervals:
            self.add(lo, hi)

    def add(self, lo, hi):
        """Insert the closed interval [lo, hi]. Raises ValueError if hi < lo."""
        if hi < lo:
            raise ValueError("hi must not be less than lo")
        self._items.append((lo, hi))
        self._items.sort()

    def overlapping(self, lo, hi):
        """Every stored interval that overlaps the closed query [lo, hi].

        Two closed intervals overlap when they share at least one point, so
        touching at an endpoint counts. Results come back in stored order
        (sorted by lo, then hi). Raises ValueError if hi < lo.
        """
        if hi < lo:
            raise ValueError("hi must not be less than lo")
        return [(a, b) for a, b in self._items if a <= hi and b >= lo]

    def covered_length(self):
        """Total length covered by the union of stored intervals.

        A single point [3, 3] has length 0. Overlapping intervals are counted
        once.
        """
        if not self._items:
            return 0
        total = 0
        cur_lo, cur_hi = self._items[0]
        for lo, hi in self._items[1:]:
            if lo > cur_hi:
                total += cur_hi - cur_lo
                cur_lo, cur_hi = lo, hi
            elif hi > cur_hi:
                cur_hi = hi
        total += cur_hi - cur_lo
        return total
