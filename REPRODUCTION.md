# Reproduction guide

## Current TestGuard Version

For the Microsoft-based TestGuard implementation, follow the root README and
[TestGuard workflows](docs/WORKFLOWS.md). New commands begin with `python -m testguard`.
New generation uses Azure OpenAI; the legacy model-generation entry points are retired.
The original target modules, manifest, suites and trajectories remain unchanged.

The rest of this document is the historical reproduction guide for the original Claude
experiment. Its commands and pricing are not current TestGuard setup instructions.

Written for someone starting from a clean machine with nothing installed but
Python and git.

## 1. Requirements

- Python 3.11 or newer (developed on 3.14.7, macOS arm64)
- About 400 MB of disk for the virtualenv
- An API credential for Claude. The first-party Anthropic API works, and so does
  any Anthropic-compatible router that proxies Claude.

No network access is needed for the oracle itself. Mutation testing, scoring and
the bug-ratification check are entirely local and offline — only test *generation*
calls the model.

## 2. Setup

```bash
git clone <repository-url> killcount
cd killcount
make setup
```

`make setup` creates `.venv` and installs `anthropic`, `pytest` and `coverage`.

## 3. Point it at your endpoint

Export your credential. Never commit it.

```bash
export ANTHROPIC_API_KEY=<your key>
```

If you are using a router rather than the first-party API, set both of these
instead. They take precedence over the `ANTHROPIC_*` variables, so they will not
disturb anything else on your machine:

```bash
export KILLCOUNT_BASE_URL=<your endpoint, e.g. https://host/v1>
export KILLCOUNT_API_KEY=<your key>
export KILLCOUNT_MODEL=<the model id your endpoint uses>   # default: claude-opus-5
```

Then confirm the endpoint works and see which optional parameters it accepts:

```bash
make probe
```

Expected output is a capability table. `basic` must say `yes`. The other rows
(`thinking`, `effort`, `tools`, `strict_tools`, `fallbacks`) may say `NO` on a
proxy; the harness reads this table and sends only what your endpoint accepts,
so a `NO` degrades quality slightly but does not break the run. The result is
cached to `eval/capabilities.json` and copied into every run directory, so the
conditions of any recorded result are always visible.

## 4. Verify the oracle before spending anything

These steps cost nothing and use no API calls.

```bash
make manifest        # regenerate the frozen mutant set
```

Expected: a per-module table totalling **666 mutants across 12 modules**. If your
totals differ, a target module has been edited — the harness refuses to score
against a stale manifest rather than silently reporting a different denominator.

## 5. Run the evaluation

```bash
make eval            # baseline and agent, 12 modules
make report          # render every results table
make verify          # cross-check the README numbers against the run data
```

Measured runtime and cost, first-party API, Claude Opus 5, effort high:

| Stage | Wall time | Actual cost |
|---|---|---|
| `make probe` | ~15 s | under $0.01 |
| baseline arm, 12 modules | ~7 min | $1.86 |
| control arm, 12 modules, budget 6 | ~20 min | $3.18 |
| agent arm, 12 modules, budget 6 | ~25 min | $4.30 |
| line-number arm, 12 modules | ~30 min | $8.16 |
| triage of the agent's 37 survivors | ~12 min | ~$1 |
| local mutation scoring, all 666 mutants | 15.6 s | $0 |

Reproducing every arm in this README costs roughly **$19**. Reproducing just the
headline comparison is about **$6**:

```bash
./.venv/bin/python -m killcount.run_eval --arm both --budget 6
```

A single module, to check the loop works before spending anything real:

```bash
./.venv/bin/python -m killcount.run_eval --arm both --modules pagination --budget 3
```

### The other arms

```bash
# six submissions with pass/fail feedback only - isolates iteration from the oracle
./.venv/bin/python -m killcount.run_eval --arm control --budget 6

# survivors reported as bare line numbers instead of diffs
./.venv/bin/python -m killcount.run_eval --arm agent_lineno --budget 6

# the bug-ratification ablation: same prompt with the contradiction clause removed
./.venv/bin/python -m killcount.run_eval --arm baseline_no_spec_clause \
    --modules pagination lru_ttl robots

# split the agent's survivors into killable and equivalence candidates
make triage
```

### Seeing it rather than reading it

```bash
make demo            # narrated walkthrough of the whole result, no API calls
make demo PACE=0     # instant
```

## 6. What you should see

- `runs/latest/{baseline,control,agent,agent_lineno}.json` — per-module scores,
  survivor lists, token usage and cost
- `runs/latest/triage_agent.json` — per-survivor verdicts with the verified
  witness program for each killable one
- `runs/latest/{arm}/suites/test_*.py` — the generated test suites themselves
- `runs/latest/capabilities.json` — the endpoint conditions for that run
- `trajectories/latest/{arm}/*.jsonl` — every model turn, tool call and tool
  response, in order, unedited

The headline claim is the mean mutation score of the agent arm against the
baseline arm over the same 666 mutants. `make report` prints it.

## 7. Determinism, and what is not deterministic

Deterministic and identical on any machine:

- the mutant set (frozen manifest, verified by source hash)
- the kill/survive verdict for a given suite against a given mutant
- the bug-ratification verdict for a given suite

Not deterministic: the model's output. Test suites vary between runs, so scores
move by a few points. The comparison stays fair because both arms face the same
frozen mutant set and the same modules; re-running changes the numbers slightly,
not the direction. Recorded runs are kept under `runs/` so the exact suites
behind every reported figure can be inspected without re-running anything.
