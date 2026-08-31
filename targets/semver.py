"""Semantic version parsing and comparison (semver.org 2.0.0 subset)."""


def parse(text):
    """Parse "MAJOR.MINOR.PATCH[-prerelease]" into (major, minor, patch, pre).

    `pre` is a tuple of dot-separated identifiers, or an empty tuple when the
    version has no prerelease part. Raises ValueError on malformed input.
    Build metadata ("+sha") is not supported and raises ValueError.
    """
    if not isinstance(text, str) or not text:
        raise ValueError("version must be a non-empty string")
    if "+" in text:
        raise ValueError("build metadata is not supported")
    core, sep, pre = text.partition("-")
    parts = core.split(".")
    if len(parts) != 3:
        raise ValueError("expected MAJOR.MINOR.PATCH")
    nums = []
    for part in parts:
        if not part.isdigit():
            raise ValueError("version components must be numeric")
        if len(part) > 1 and part[0] == "0":
            raise ValueError("version components must not have leading zeros")
        nums.append(int(part))
    if sep and not pre:
        raise ValueError("empty prerelease")
    ids = tuple(pre.split(".")) if pre else ()
    for ident in ids:
        if not ident:
            raise ValueError("empty prerelease identifier")
    return (nums[0], nums[1], nums[2], ids)


def _pre_key(ident):
    """Numeric identifiers sort below alphanumeric ones."""
    if ident.isdigit():
        return (0, int(ident), "")
    return (1, 0, ident)


def compare(a, b):
    """Return -1, 0 or 1 ordering versions `a` and `b`.

    Core versions compare numerically. A version with a prerelease sorts BELOW
    the same version without one. Prerelease identifiers compare left to right;
    numeric identifiers sort below alphanumeric ones, and a shorter prerelease
    sorts below a longer one when all preceding identifiers are equal.
    """
    va, vb = parse(a), parse(b)
    if va[:3] != vb[:3]:
        return -1 if va[:3] < vb[:3] else 1
    pa, pb = va[3], vb[3]
    if not pa and not pb:
        return 0
    if not pa:
        return 1
    if not pb:
        return -1
    for ia, ib in zip(pa, pb):
        ka, kb = _pre_key(ia), _pre_key(ib)
        if ka != kb:
            return -1 if ka < kb else 1
    if len(pa) == len(pb):
        return 0
    return -1 if len(pa) < len(pb) else 1
