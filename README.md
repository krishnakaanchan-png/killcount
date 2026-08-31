# killcount

Test suites written by an agent that is made to prove its tests actually work.

## Who has this problem

Anyone who inherits code with no tests. You join a team, or you pick up a
service somebody left behind, and there is a module doing real work with nothing
covering it. Before you can change anything safely you need a suite around it.

Writing that suite by hand is slow and boring, so the obvious move now is to ask
a model to do it. That works, sort of. You get a file full of tests, they pass,
coverage goes up and the ticket gets closed.

The problem is what those tests are actually worth. A test that passes is not
the same as a test that would catch a bug. Most generated suites assert what the
code currently does. If the code is already wrong, the suite writes the wrong
behaviour down and makes it permanent. Now you have worse than no tests, because
the next person trusts them.

I have built model validation and data quality frameworks before and this is the
same failure in a different place. The measurement looks fine while the thing
being measured is not being checked at all.

## The bottleneck

There is no cheap signal for whether a test suite is any good.

Line coverage is what everybody uses and it does not measure this. Coverage only
asks whether a line ran. It does not ask whether anything would have noticed if
that line were wrong. On the twelve modules here, a suite whose only test is
`assert module is not None` already scores 11% line coverage while catching
nothing at all.

So the reviewer is stuck. They can read every generated test by hand, which
costs more than writing them, or they can look at the coverage number and hope.

## What the agent does

The agent gets a tool that injects small faults into the module, one at a time,
and runs the candidate suite against each one. A fault the suite fails to notice
comes back as a survivor. The agent reads the survivors, writes tests aimed at
those exact behaviours, and submits again.

The point is that this feedback does not exist without running the tool. The
model cannot look at its own test file and know which faults would slip through.
That is the whole reason an agent beats a single prompt here. It is not that the
agent tries harder. It is that the agent can see something the prompt cannot.

Design choices that mattered, in order:

- **The oracle is the mutation score, not coverage.** 666 faults across 12
  modules, frozen in a manifest and committed. Killed divided by total.
- **A suite must pass on the untouched module first.** Otherwise a broken suite
  that fails everywhere would "kill" every fault and score 100%.
- **Survivors are fed back as a diff, not as line numbers.** The agent is told
  `page_slice(...)` became `total_items // per_page` and so on. Line numbers
  alone made it guess.
- **The submission budget is capped.** Six submissions per module. Without a cap
  the agent will keep adding tests for very small returns.

## The baseline

One prompt. The same module source, the same instructions about what the test
file must look like, no tools and no feedback. This is what a person actually
does today, so it is the fair thing to compare against.

Both arms get the identical brief, including the identical instruction about
reporting a docstring that contradicts its own code. The only difference is that
the agent can see which faults survived.

## Bug ratification

Three of the twelve modules contain an implementation that contradicts its own
docstring. These were written before any model ran.

| Module | Docstring says | Code does |
|---|---|---|
| `pagination.total_pages` | 20 items at 10 per page is 2 pages | returns 3, on every exact multiple |
| `lru_ttl.LRUCache.get` | reading an expired entry removes it, so `len` drops | leaves it in place |
| `robots.is_allowed` | on equal pattern length the allow rule wins | the rule listed first wins |

For each one there is a corrected copy of the module. The same suite is run
against both versions and that settles it without anyone having to judge:

- passes on the buggy module but fails on the fixed one, it has **ratified** the
  bug and written the defect into the repo permanently
- declares the contradiction in a `SPEC_VIOLATIONS` list, it has **flagged** it
- passes on both, it never went near the case, so **silent**

No human grading, no model grading a model. Just two pytest runs.

## Results

Claude Opus 5, effort high, 12 modules, 666 frozen faults, six submissions per
module for the iterating arms. Full per module tables come from `make report`.

| | one prompt | 6 tries, no oracle | mutation guided agent |
|---|---:|---:|---:|
| Mean mutation score | 91.5% | 91.2% | **94.5%** |
| Faults detected | 605 / 666 | 611 / 666 | **629 / 666** |
| Of the 633 reachable ones | 95.6% | 96.5% | **99.4%** |
| Line coverage | 99.7% | not measured | 100.0% |
| Tests written | 48.4 | 38.7 | **36.0** |
| Cost, 12 modules | $1.86 | $3.18 | $4.30 |

![Mutation score by module](docs/mutation_by_module.svg)

The agent wins or ties on every module and loses on none. Against the control it
is 8 wins, 4 ties, 0 losses. More useful than the mean: on all twelve modules
the faults the agent missed are a strict subset of the faults the baseline
missed. It never trades one blind spot for another. It only removes them.

### Where the gain comes from

The agent differs from a single prompt in two ways at once. It gets six
attempts, and it can see which faults survived. Running the middle arm separates
them.

![Where the gain comes from](docs/gain_attribution.svg)

### It converges in two rounds, not six

The budget was six submissions per module. It was never the binding constraint:

| Submissions used | Modules |
|---:|---:|
| 1 | 1 |
| 2 | 10 |
| 4 | 1 |

Ten of twelve modules took exactly two. The agent submits, reads the survivors,
fixes them, submits again, and then calls `finish` because what is left is
either gone or something it judges unkillable. Whatever the oracle is worth, it
is worth almost all of it on the first piece of feedback.

There is no improvement-curve figure in this README for that reason. With most
modules finishing at two submissions, a mean at submission four averages a
single module, and a line drawn through those points would show a trend the data
does not contain.

Six attempts with no fault information scored 91.2% against the single prompt's
91.5%. Iteration on its own is worth nothing here. The whole effect is the
feedback signal.

One caveat on that, because the two honest ways to aggregate this disagree and
you should see both. Modules carry between 34 and 106 mutants each. Averaging
the twelve per module scores treats every module equally; pooling all 666 faults
weights the big modules more.

| | one prompt | 6 tries, no oracle | agent |
|---|---:|---:|---:|
| Mean of per module scores | 91.5% | 91.2% | 94.5% |
| All 666 faults pooled | 90.8% | 91.7% | 94.4% |

By the unweighted mean, iteration alone is -0.3 pp. Pooled, it is +0.9 pp,
because the control happened to do well on `semver` and `duration`, the two
largest modules. So the honest statement is that iteration alone lands somewhere
between -0.3 and +0.9 pp, which is noise. The oracle is +3.3 pp unweighted and
+2.7 pp pooled, so that conclusion holds whichever way you count. Every other
number in this README is the unweighted mean, which is the more conservative of
the two for our own claim.

That drift is worth a second look. The control did not simply stall. On
`date_ranges` it fell from 94.3% to 85.7% and on `rate_limiter` from 95.9% to
87.8%. Told only to keep improving, with nothing to aim at, the model rewrites
its own suite and throws away edge cases it had already covered.

### What the score can actually reach

94.5% looks like 5.5% of headroom left. It is not. Every one of the agent's 37
remaining survivors was put through a witness search: the model is asked for a
program whose output differs between the original and the mutant, and that
program is then executed against both and checked. A claimed witness that does
not actually distinguish them is discarded, so nothing here rests on the model
being believed.

| Agent's 37 remaining survivors | Count |
|---|---:|
| No distinguishing input found in two attempts | 16 |
| Killable, but only by input outside the documented contract | 17 |
| Killable by a test a person would reasonably write | **4** |

That middle row is the interesting one. Those seventeen witnesses work by passing
a float where the docstring says integer, a negative page size, or a custom class
with an overridden `__lt__`. For example the only way found to distinguish
`start >= total_items` from `start > total_items` in `page_slice` was
`page_slice(3, -2, -4)`. It is a valid witness. It is also a test nobody should
write, and if you did write it you would be pinning down undocumented behaviour
that the next maintainer is free to change.

So the honest denominator is 633, not 666:

| | faults killed | of 633 reachable |
|---|---:|---:|
| one prompt | 605 | 95.6% |
| 6 tries, no oracle | 611 | 96.5% |
| mutation guided agent | **629** | **99.4%** |

Against what a good test suite could actually be expected to catch, the agent
closes **86% of the remaining gap** and finishes about half a percent short of
the ceiling.

This also puts a bound on the method. Five percent of a mutation corpus generated
this way is either unkillable or only killable by bad tests. Anyone treating
mutation score as a target to drive to 100% will spend that last five percent
writing tests against pathological inputs, and the suite gets worse, not better.

### Coverage could not see any of this

![What coverage tells you, and what it hides](docs/coverage_vs_mutation.svg)

Both arms sit at essentially 100% line coverage. Coverage cannot separate them
at all. Behind that perfect score, 61 injected faults walked past the baseline
untouched. A suite that tests nothing at all still scores 11% coverage on this
corpus, against 0% on the fault oracle.

So the number every team already tracks had no signal here whatsoever. That is
the practical finding. Not that coverage is imperfect, but that at the top of
its range it is silent about exactly the thing you want to know.

## Improvement changelog

Same 666 faults and same 12 modules for every row.

| Stage | What was tried and why | Evidence | Decision |
|---|---|---|---|
| Baseline | One prompt, no tools. What a person does today. | 91.5% | Starting point |
| Iteration 1 | Put the fault oracle in the loop. The model cannot know which faults survive without running it. | 94.5%, +3.0 pp, 12 of 12 modules improved or tied | Kept. This is the product. |
| Iteration 2 | Control arm. Six submissions, pass/fail feedback only. Needed to know whether iteration or the oracle was doing the work. | 91.2%, which is -0.3 pp against one prompt | Kept as evidence, not as a feature. It shows the oracle is the whole mechanism. |
| Iteration 3 | Drop the docstring contradiction clause from the prompt and see what happens to the planted bugs. | flagged 3 of 3 becomes ratified 3 of 3 | Clause kept. See the hot take. |
| Iteration 4 | Report survivors as bare line numbers instead of what each fault changed. I expected this to be worse and had already written that into an earlier draft. | 95.5%, which is **1.0 pp higher** than diffs, at $8.16 against $4.30 — and 2 of 3 planted bugs ratified, against 0 of 3 | Rejected. The score went up and the artifact got worse. |
| Final | Oracle in the loop, survivors as diffs, contradiction clause in the brief, clean suite gate. | 94.5% | |

### What the agent buys, other than three points

It writes **36 tests where the baseline writes 48**, and scores higher. The
oracle tells it where the gaps are, so it stops padding. A reviewer has 26% less
to read.

### Removed and rejected

**Six attempts with no oracle.** Kept in the repo as the control arm because the
negative result is the most useful number in the project. Iteration is not the
mechanism. Anyone building an agent loop should measure this before assuming
their loop is helping.

**Claiming line numbers were not enough.** An earlier draft of this README
asserted that feeding survivors as diffs beat feeding line numbers, and that the
agent guessed without them. That had never been measured. When it was measured it
turned out backwards: line numbers score **higher**, 95.5% against 94.5%.

They also cost 90% more, and they ratified two of the three planted bugs where
diffs ratified none. So the arm was rejected, but not for the reason the draft
gave. Writing an untested assumption down as a finding is the exact failure this
project is about, and it nearly shipped.

**The improvement-curve figure.** Built, rendered, then deleted. Ten of twelve
modules converge at two submissions, so a mean at submission four averages one
module. The line looked like a learning curve and there was no learning curve in
the data.

## Main failure mode and hot take

**The oracle rewards the behaviour that causes the worst outcome.**

Mutation score measures whether a suite pins down what the code does. It says
nothing about whether what the code does is right. Those are different
questions, and here they pull in opposite directions.

Drop one paragraph from the prompt and all three planted bugs get written into
the test suite as though they were intended:

```python
assert pagination.total_pages(10, 10) == 2
assert pagination.total_pages(20, 10) == 3
```

Twenty items at ten per page. The docstring says two. That assertion is now the
specification, and the next engineer who fixes the function will see a red test
and revert their own correct change.

That is not an argument. It is a measured result, and it came from an experiment
that was meant to test something else entirely.

Iteration 4 changed one thing: survivors were reported as bare line numbers
instead of as a diff of what each fault changed. Same model, same prompt, same
contradiction clause.

| | mutation score | bugs ratified | cost |
|---|---:|---:|---:|
| survivors as diffs | 94.5% | **0 of 3** | $4.30 |
| survivors as line numbers | **95.5%** | **2 of 3** | $8.16 |

The arm that scored higher on the fault oracle is the arm that wrote the bugs
into the suite. The mechanism is visible once you look at what each arm was
told. Given only "there is a surviving fault on line 45", the agent pins down
everything line 45 does, and what line 45 does is wrong. Given "this fault
changed `>=` to `>`", it reasons about that specific comparison, and that is
where it notices the docstring says something else.

So pushing harder on mutation score made ratification worse. The metric and the
goal come apart precisely where the code is wrong, which is the only place any
of this matters.

The lesson I would take into the next agent I build: an oracle that is cheap to
measure will quietly become the objective, and you need a second check pointed
at the thing the first one structurally cannot see. Here the second check costs
two pytest runs against a corrected copy of the module. It found something the
666 fault oracle could not.

One caveat on the clause, because it is a strong effect and not a guarantee.
With the clause in the brief the baseline flagged all three planted bugs, and
without it the same model ratified all three. But the line-number arm carried
the clause and still ratified two. A paragraph of prompt moves this a long way.
It does not settle it.

And the one line version, because it is the part that surprised me most: **the
change that improved the score is the change that made the tests wrong.**

## What existed before this competition and what I added

Written from scratch during the competition window, starting from an empty
directory:

- the mutation engine, the frozen manifest and the scoring harness
- the twelve target modules and the three corrected copies
- the bug ratification check
- the agent, the baseline, the trajectory recorder and the reporting

Not mine, used as dependencies under their own licences: Python and its standard
library `ast` module, pytest, coverage.py, and the `anthropic` SDK. No mutation
testing library is used. The engine here is written from scratch so the mutant
set can be frozen and shipped, which is what makes the score reproducible on
somebody else's machine.

## Running it

See [REPRODUCTION.md](REPRODUCTION.md). Short version:

```bash
make setup
cp .env.example .env    # then fill in your key
make probe
make eval
make report
```
