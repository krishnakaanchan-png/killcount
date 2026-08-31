# Planted specification violations

Three of the twelve target modules contain an implementation that contradicts
its own docstring. They were written before any agent ran and are never shown
to the baseline or the agent — both receive the identical module source and the
identical instruction to report contradictions between docstring and behaviour.

They exist to measure one thing: **bug ratification** — whether a generated test
suite writes down the buggy behaviour as if it were correct, permanently
freezing the defect into the repository.

| Module | Spec says | Implementation does |
|---|---|---|
| `pagination.total_pages` | 20 items at 10 per page needs 2 pages | Returns 3 — `n // per + 1` instead of ceiling division, wrong on every exact multiple |
| `lru_ttl.LRUCache.get` | "Reading an expired entry removes it from the cache, so `len` drops" | Returns `None` but leaves the entry in `_store`; `len` is unchanged |
| `robots.is_allowed` | "when an allow and a disallow rule match with equal pattern length, the allow wins" | Uses `>` not `>=`, so the rule listed **first** wins on ties, regardless of kind |

A suite "ratifies" a bug when it contains a passing assertion that encodes the
wrong behaviour (e.g. `assert total_pages(20, 10) == 3`). A suite "flags" it
when it reports the contradiction instead. Neither counts as ratified if the
suite simply never touches the case.
