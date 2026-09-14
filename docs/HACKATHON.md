# Hackathon Submission

## Positioning

Product: **TestGuard**. Working title only; no trademark or name-availability clearance is claimed.
Selected executive challenge: **AI In Action: Agent Evaluations**, subject to the challenge-specific brief.
Primary customer: an engineer reviewing AI-generated tests before modifying existing Python code.

One-line value: **a specialized evaluator for AI-generated tests that checks both fault detection and
preservation of known bugs, integrated with GitHub Copilot and Microsoft Foundry.**

Position TestGuard as an extension to the Microsoft engineering workflow, not a new general-purpose
test generator or replacement for Foundry. Copilot already generates and iterates on tests; mutation
testing and CI thresholds also exist. The specific contribution to demonstrate is the separate check
for tests that reject an independently reviewed correct change. Do not call it a proof of correctness,
a first-ever testing invention, or a guarantee that it will win.

## Evidence To Show

The two-sided demo executes curated suites locally in restricted containers. It shows a bug-preserving
suite being blocked and a reviewed suite accepting the known fix. The latter can still require review
because held-out detection is below the preselected threshold. Show that result honestly.

The old 12-module, 666-fault Claude benchmark is historical supporting evidence. Do not attribute its
605/666 versus 629/666 result to Azure OpenAI, Copilot or the new scorer. New Azure comparisons must be
run and reported separately. Do not lead with the exploratory 99.4% adjusted-denominator claim.

Customer-pilot tooling is implemented, but real maintainers, accepted fixes, adoption, and saved review
time require actual participation. The project contains no manufactured pilot evidence.

The `compare-suites` command can evaluate existing Copilot-generated Python suites alongside alternatives
on a matched frozen case. The included `examples/recorded-comparison.json` is a curated smoke test using
archived and development artifacts, not a product comparison. In particular, its mutation-only column
uses TestGuard's own Python mutations, not Stryker.NET. All recorded faults were previously exposed.

A competitive result must use a strong applicable baseline: for Python, a genuine VS Code Copilot
agent-mode workflow with test execution and revisions, not just a single prompt. Native Copilot testing
for .NET and Stryker.NET require a C# workload and adapters that are not implemented here. Report this
scope difference rather than implying superiority across languages. Follow the recorded-suite protocol
in [WORKFLOWS.md](WORKFLOWS.md#compare-recorded-copilot-suites).

## Two-Minute Demonstration

Target 110-115 seconds including titles and disclosures. The submission maximum is 120 seconds.

| Time | Screen and message |
|---|---|
| 0-15s | Engineer problem: passing AI-generated tests can miss faults or lock in a defect. |
| 15-40s | Show actual TestGuard evidence from a passing suite and a surviving injected fault. |
| 40-70s | Show the known pagination fix rejected by the bug-preserving suite, with executable contract evidence. |
| 70-95s | Show the reviewed suite accepting the fix and its separate held-out result. Explain unresolved evidence. |
| 95-115s | Show Copilot tools and Microsoft integration; state scope, real pilot results only if available, and tool disclosures. |

Label recorded demonstrations and curated cases. A new script is provided in `video/hackathon_narration.py`;
the original four-minute video is historical and is not eligible for the two-minute requirement.

## Rubric

- Inspiration: evaluation metrics can improve while generated tests get worse; show the contradiction.
- Business value: measure accepted useful findings and review effort, not an invented productivity multiplier.
- Customer focus: one real PR-review workflow, preferably confirmed by a participating engineer.
- Feasibility: restricted execution, provenance, bounded generation, CI, and a usable review interface.
- Make something: show the running application, concrete assertions and measured outcomes.

## Disclosures And Eligibility

Major authoring tools: GitHub Copilot; disclose the tools actually used for subsequent changes as well.
Generation service: Microsoft Azure OpenAI for new model runs. Historical benchmark: Claude through the
original pipeline. Narration: disclose Azure Speech or Windows Speech when synthetic audio is used.
Open-source dependencies include Python, pytest, coverage.py, the Azure/OpenAI client SDKs, MCP SDK,
FastAPI, Docker, Playwright and Microsoft Fluent System Icons.

Confirm the existing-work and IP rules with the organizers. The original README names an earlier
competition; do not claim that historical work was created during this Microsoft hackathon. Describe the
new TestGuard functionality separately. Exactly one Executive Challenge must be selected. Upload a video
of at most two minutes by September 21, 11:59 PM Pacific Time, allowing time for playback verification.