# Agent trajectories

Every model turn, tool call and tool response was written to disk as it
happened. Nothing here was reconstructed or edited afterwards.

## Layout

```
trajectories/latest/
  baseline/                 12 files  one prompt, no tools
  control/                  12 files  six submissions, pass/fail feedback only
  agent/                    12 files  six submissions, surviving faults fed back
  agent_lineno/             12 files  survivors reported as bare line numbers
  baseline_no_spec_clause/   3 files  the bug ratification ablation
  triage/                   12 files  witness search over surviving mutants
```

One file per module per arm, JSON Lines, one record per event, in order.

## Record format

Each line is `{"t": seconds_since_start, "type": ..., "data": ...}`.

| `type` | What it holds |
|---|---|
| `meta` | Arm, module, model id, budget, and the endpoint capability probe for that run |
| `system` | The full system prompt the agent was given, verbatim |
| `user` | The task message, including the module source the agent saw |
| `assistant` | The complete response content blocks, including tool calls, plus token usage |
| `tool_call` | Tool name and the exact arguments, so a submitted test file is recoverable |
| `tool_result` | What the tool returned: clean pass/fail, mutation score, survivor count, and the feedback text the agent read next |
| `evaluation` | Final scored result for the arm |
| `final` | Token totals, cost and wall time |

## Reading one

The interesting pairs are `tool_call` then the matching `tool_result`. The
`tool_result.content` field is the literal text the agent saw, so you can follow
exactly what information shaped its next move.

```bash
# every submission and what it scored, for one module
python - <<'PY'
import json
for line in open("trajectories/latest/agent/rate_limiter.jsonl"):
    row = json.loads(line)
    if row["type"] == "tool_result":
        d = row["data"]
        print(d.get("submission"), d.get("score"), d.get("survivors"), "survivors")
PY
```

## Human checkpoints

There are none inside a run, by design. The loop is fully automatic and its only
consequential action is writing test files into a temporary directory that is
deleted afterwards. Nothing touches a real repository, a network service or a
user's data.

The human checkpoints in this project sit around the runs rather than inside
them: the target modules and the mutant manifest were frozen and committed
before any model ran, the equivalence verdicts in `runs/latest/triage_agent.json`
are model proposals that a person still has to accept, and no generated test
suite was copied into the target corpus at any point.

## Retries and failures

Visible in the traces rather than hidden:

- 3 of 12 first submissions in the `agent` arm failed to run against the
  unmutated module and were rejected by the clean-suite gate. The agent saw the
  pytest error and fixed it on the next turn.
- The endpoint capability probe is recorded in every `meta` record, so if a run
  was made against an endpoint that rejected adaptive thinking or effort, that
  is visible in the trace rather than something you have to take on trust.

## Credentials

None. Nothing in `trajectories/` or `runs/` contains an API key, and `.env` is
gitignored. The only endpoint information recorded is the base URL and the model
id, which are needed to interpret the results.
