"""robots.txt path-rule matching."""


def _match(pattern, path):
    """Glob-style match supporting '*' (any run) and a trailing '$' anchor."""
    anchored = pattern.endswith("$")
    if anchored:
        pattern = pattern[:-1]
    parts = pattern.split("*")
    if not path.startswith(parts[0]):
        return False
    pos = len(parts[0])
    for part in parts[1:]:
        if part == "":
            continue
        found = path.find(part, pos)
        if found == -1:
            return False
        pos = found + len(part)
    if anchored:
        return pos == len(path) and (len(parts) == 1 or path.endswith(parts[-1]))
    return True


def is_allowed(rules, path):
    """Whether `path` may be fetched, given a list of (kind, pattern) rules.

    `kind` is either "allow" or "disallow". The rule with the longest matching
    pattern wins; when an allow and a disallow rule match with equal pattern
    length, the allow wins. A path matched by no rule is allowed. An empty
    disallow pattern matches nothing.
    """
    best_kind = None
    best_len = -1
    for kind, pattern in rules:
        if kind == "disallow" and pattern == "":
            continue
        if not _match(pattern, path):
            continue
        if len(pattern) > best_len:
            best_len = len(pattern)
            best_kind = kind
        elif len(pattern) == best_len and kind == "allow":
            best_kind = kind
    if best_kind is None:
        return True
    return best_kind == "allow"
