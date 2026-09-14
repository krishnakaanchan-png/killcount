# TestGuard Workflows

All commands use the selected project virtual environment. The default runner is Docker.
The `killcount` package and `runs/latest` are historical artifacts; new evidence lives under `.testguard`.

## Evaluate Existing Tests

Use `testguard.demo.json` as a project schema example. Point `source_path` and `suite_path` at your
module and test file. All file references resolve relative to the project JSON and must remain in
the workspace. Supported input is one self-contained module, pytest and the Python standard library.

```powershell
python -m testguard evaluate project.json
python -m testguard report RUN_ID
python -m testguard report RUN_ID --format json --out .build/report.json
python -m testguard verify RUN_ID
python -m testguard ci project.json --suite candidate.py
```

Policy outcomes are `invalid`, `inconclusive`, `blocked`, `review_required`, or `meets_policy`.
Feedback rounds can also return `feedback_ready`; they cannot establish a final pass.
No approved fix/refactor means acceptance is unmeasured and requires review.

## GitHub Copilot

Enable the server in `.vscode/mcp.json`. Its Python command resolves to VS Code's selected interpreter.
Available tools are `begin_evaluation`, `begin_project`, `evaluate_tests`, `investigate_survivor`, and
`get_feedback`. They run restricted workers and never expose held-out results or approve requirements.

Suggested request: "Use TestGuard to begin project.json, improve the pytest suite using feedback,
and show me the proposed file and any unresolved contracts. Do not finalize the held-out evaluation."

After review, finalize the exact selected file outside the agent tool loop:

```powershell
python -m testguard finalize RUN_ID --suite candidate.py
python -m testguard serve
```

An MCP interface restriction does not hide local files from unrestricted Copilot terminal tools.
For rigorous experiments, put final evaluation cases in a protected environment the agent cannot read.

## Contract Proposals

Provide an accepted requirements document. Azure can propose a reference change and a regression test;
TestGuard executes the pair but keeps it pending. Original failing regression tests remain separate
from passing characterization suites.

```powershell
python -m testguard propose-contract project.json --requirements requirements.md --out proposals/case1 --allow-code-upload
python -m testguard approve-contract proposals/case1/project.json --variant VARIANT_ID --reviewer "Reviewer" --reason "Confirmed against accepted requirement" --out proposals/case1/approved.json
python -m testguard evaluate proposals/case1/approved.json --suite candidate.py
```

The reviewer must independently verify the requirement, authority and reference change. Approval is
an explicit declaration by the operator, not authenticated organizational sign-off. The evaluator still
requires the regression to fail on the original and pass on the fix; a refactor contract must pass on both.

## Historical Regression Collection

Use a local clone of an approved repository. Select a known buggy revision and its accepted fix, provide
the contract test yourself, and cite the accepted issue/PR or requirement. No automatic search or download
of private repositories occurs. The importer resolves commits without checking out or changing the repo.

```powershell
python -m testguard import-history PATH_TO_REPO --buggy BUG_COMMIT --fixed FIX_COMMIT --module-path src/module.py --contract-test contract.py --out cases/real-fix --reviewer "Maintainer" --requirement "Expected behavior" --authority "Accepted issue or PR reference"
```

The fixed version is the original module for evaluation. The historical buggy version is a held-out
negative variant. Provenance records both commits and content hashes. Execution is not considered verified
until the evaluator runs the contract. Account for repository licensing and possible training-data exposure.
Imports involving external dependencies need a separately reviewed runner image and adapter; do not silently
install arbitrary dependencies at test execution time.

## Controlled Comparisons

Add project JSON paths to a benchmark manifest following `examples/benchmark.json`. The included manifest
has only one curated development case and is not a real-world benchmark claim.

```powershell
python -m testguard benchmark examples/benchmark.json --repeats 3 --budget 6 --deployments DEPLOYMENT_A DEPLOYMENT_B --allow-code-upload
```

Five arms share source and requirements: one-shot baseline, pass/fail control, coverage-guided,
mutation-only, and two-sided TestGuard. Held-out results are computed after generation stops and never
returned to the model. The control retains its last passing suite, without mutation-based selection.
The mutation arm selects by visible mutation score; TestGuard prioritizes fewer contract violations.

The report retains failed trials and unknown costs. Paired gains are grouped by project; intervals are
project-cluster bootstrap summaries, omitted below two projects and not a general reliability guarantee.
Repeated model runs on one project are not treated as independent projects. Reusing exposed test cases
invalidates a claim of unseen evaluation even if a new local run ID is created.

## Compare Recorded Copilot Suites

Use `compare-suites` to assess existing suite artifacts without generating new tests or calling a model.
This is separate from `benchmark`, whose arms are generated through the Azure client. A mutation-only
policy column describes how the same measured suite would fare without the contract gate; it does not
mean Stryker or a separate mutation-guided generator was run.

```powershell
python -m testguard suite-info project.json --suite copilot-suite.py
python -m testguard compare-suites comparison.json --validate-only
python -m testguard compare-suites comparison.json --format markdown --out .build/comparison.md
python -m testguard compare-suites comparison.json --format json --out .build/comparison.json
```

Each non-validation command performs a new evaluation and preserves a new comparison directory. The
comparison also automatically saves both output formats, so a second run is not needed to obtain both.
Use the returned `result_path` and `markdown_path`, or find them under `.testguard/comparisons/COMPARISON_ID`.

### Collect Comparable Artifacts

1. Choose the exact same self-contained Python module, source revision, accepted requirements and
	execution environment for every candidate. Freeze evaluation cases and policy thresholds before
	generation. Keep final-only cases in a separate environment the agent cannot inspect.
2. Run a genuine GitHub Copilot agent-mode baseline in VS Code, allowing its normal test execution,
	debugging and revisions. Use a fresh session and record the actual product/version, selected model
	if reported, prompt, tool access and submission budget. A one-shot prompt alone is not the strongest
	practical comparison. Do not label an Azure SDK run as a Copilot run.
3. Produce alternative suites with the specific workflows being evaluated, such as Copilot with
	TestGuard feedback. Keep source and requirements identical; record which feedback was actually
	available. Only include a mutation-guided generation arm when that workflow was genuinely run.
	Merely displaying the mutation-only policy column is not such an experiment.
4. Retain final suites and recordings before revealing final evaluation results. Use `suite-info` to
	inspect their hashes. `source_sha256` uses UTF-8 source text with normalized newlines, not necessarily
	the raw-file hash of a Windows CRLF file. The importer snapshots the suite and its computed hash.
5. Describe all candidates in a manifest following `examples/recorded-comparison.json`, then preflight
	and evaluate it. Every workload/trial must include the named reference and at least one alternative.
	Use the same candidate ID across repeated trials and distinct `repeat` values; do not duplicate a
	workload/candidate/trial to inflate the sample.

### Manifest And Evidence

The top-level fields are `schema_version: 1`, `language: "python"`, `evidence_kind` (`recorded` or
`curated`), a `label`, the reference candidate ID, and `workloads`. Each workload has an ID, a
`project_path` and `suites`. Every suite contains `id`, `suite_path`, `source_sha256`, optional
`repeat` (default 0), and `generation` provenance:

| Field | Meaning |
|---|---|
| `product` | Actual generating product, not the desired attribution |
| `workflow` | Actual interaction and tool workflow used |
| `model` | Reported model name, or explicit `null` if unavailable |
| `version` | Product version when known; otherwise `null` |
| `feedback` | `none`, `test-results`, `coverage`, `mutation`, `two-sided`, or `not-recorded` |
| `holdout_access` | `not-exposed`, `exposed`, or `unknown` |
| `submission_budget` / `submissions_used` | Actual limits and use when known; otherwise `null` |
| `estimated_cost_usd` | Declared generation cost when known; otherwise `null`, never assumed zero |
| `recording_path` | Optional generation transcript or provenance record, snapshotted and hashed |

Paths in the comparison manifest resolve relative to that manifest; paths inside each project resolve
relative to the project JSON. All inputs must remain inside the workspace. Unknown fields, missing
provenance, duplicate trials, source mismatches and non-Python language declarations are rejected
before any candidate executes. The generation record is operator-provided evidence, not authenticated
proof of model identity or absence of leakage. Do not put credentials or unauthorized data in it.

### Interpret Results

Both policies use the same measured fault outcomes and the same preselected thresholds. The two-sided
decision additionally considers the reviewed reference changes and contracts. The report retains
invalid suites, infrastructure errors, inconclusive faults and unmeasured positive-change acceptance.
Paired detection differences are descriptive, and unmatched budgets or unreported models remain
explicit. The command exits nonzero for execution errors; a measured blocked suite is an observation,
not a failure of the comparison command. Use `check` or `ci` for an acceptance gate.

Previously exposed/unknown holdouts and curated examples are labeled `diagnostic_only`. An unexposed
declaration plus a recording remains operator-declared provenance, not independently verified
generalization. Do not infer a product win from unequal budgets, different models, curated examples,
or repeated runs on a single workload. The example's historical suite can pass the mutation threshold
while the same two-sided evaluation blocks it for rejecting the reviewed fix; the point is the changed
review decision, not an invented improvement in fault detection.

GitHub Copilot testing for .NET and Stryker.NET require .NET workloads. This Python-only importer does
not run those tools or establish a comparison against them. A future .NET adapter should reuse a
proven mutation runner and retain the same independent approved-change checks.

## Reviewer Pilot

The review app records reviewer, rationale, decision and elapsed review time. CLI review can supply a
measured duration explicitly. Decisions annotate evidence; they never rewrite scores or approve contracts.
Runs labeled `Curated:` are excluded from pilot totals, so exercising the demonstration does not appear
as customer adoption.

```powershell
python -m testguard review RUN_ID --finding FINDING_ID --reviewer "Engineer" --decision accepted --comment "Confirmed boundary defect" --seconds 90
python -m testguard pilot-report
python -m testguard pilot-report --csv --out .build/pilot.csv
```

Recruit actual maintainers, use comparable tasks and a baseline, obtain consent, and separate synthetic
reviewer exercises from customer observations. The software collects data; it cannot manufacture adoption,
independent review or engineering-hours saved. No such outcomes are pre-populated.