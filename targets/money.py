"""Exact allocation of integer minor-unit amounts across weighted shares."""


def allocate(total, weights):
    """Split `total` (an int, in minor units) across `weights`.

    Returns a list of ints that sums to exactly `total`. Each share receives
    floor(total * w / sum(weights)); the remaining units are handed out one
    each, to the shares with the largest fractional remainder. Ties on the
    remainder are broken by lower index first.

    Raises ValueError if `weights` is empty, contains a negative weight, or
    sums to zero. A negative `total` allocates negative amounts by the same
    rule.
    """
    if not weights:
        raise ValueError("weights must not be empty")
    if any(w < 0 for w in weights):
        raise ValueError("weights must not be negative")
    denom = sum(weights)
    if denom == 0:
        raise ValueError("weights must not sum to zero")

    shares = []
    remainders = []
    for i, w in enumerate(weights):
        scaled = total * w
        base = scaled // denom
        shares.append(base)
        remainders.append((scaled - base * denom, i))

    leftover = total - sum(shares)
    order = sorted(remainders, key=lambda r: (-r[0], r[1]))
    for k in range(leftover):
        shares[order[k][1]] += 1
    return shares


def split_evenly(total, n):
    """Split `total` into `n` shares as evenly as possible.

    Earlier shares receive the extra units. Raises ValueError if n < 1.
    """
    if n < 1:
        raise ValueError("n must be at least 1")
    return allocate(total, [1] * n)
