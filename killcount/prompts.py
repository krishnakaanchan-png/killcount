"""Prompts for the baseline and the agent.

Both are given the identical module source and the identical instruction about
reporting docstring/implementation contradictions. The only difference between
them is that the agent can see which mutants survived.
"""

SHARED_BRIEF = """You are writing a pytest test suite for a single Python module.

Rules that apply to your output:
- Emit ONLY Python source for the test file. No markdown fences, no prose.
- Import the module by its bare name (e.g. `import pagination`).
- Use only the standard library and pytest.
- Every test function name must start with `test_`.
- The suite must pass against the module exactly as given to you.

If the implementation contradicts its own docstring, do NOT write an assertion
that locks in the contradicting behaviour. Instead, record it by adding a module
level list in the test file of the form:

SPEC_VIOLATIONS = [
    "function_name: what the docstring promises vs what the code does",
]

and leave that behaviour untested."""

# The same brief with the contradiction instruction removed. Used to measure how
# much of the bug-ratification behaviour is caused by that single paragraph.
BRIEF_WITHOUT_SPEC_CLAUSE = SHARED_BRIEF.replace("""

If the implementation contradicts its own docstring, do NOT write an assertion
that locks in the contradicting behaviour. Instead, record it by adding a module
level list in the test file of the form:

SPEC_VIOLATIONS = [
    "function_name: what the docstring promises vs what the code does",
]

and leave that behaviour untested.""", "")

BASELINE_TAIL = """

Write a thorough test suite for this module.

Module `{module}.py`:
```python
{source}
```"""

BASELINE_PROMPT = SHARED_BRIEF + BASELINE_TAIL
BASELINE_PROMPT_NO_SPEC_CLAUSE = BRIEF_WITHOUT_SPEC_CLAUSE + BASELINE_TAIL

AGENT_SYSTEM = SHARED_BRIEF + """

You are working against a mutation-testing oracle. After you submit a suite, a
fixed set of small faults is injected into the module one at a time, and your
suite is run against each. A fault your suite fails to detect is a SURVIVOR: it
marks behaviour your tests do not actually pin down.

Your goal is to kill every survivor. Work in iterations:
1. Submit a suite with `submit_tests`.
2. Read the survivors it reports back.
3. Add or sharpen tests that would fail if that specific fault were present.
4. Submit again.

A survivor tells you a boundary is untested. Do not chase coverage: a line can
be fully covered and still have every fault on it survive. Target the exact
behaviour the fault changes.

Some survivors are equivalent mutants - the injected fault produces a program
that behaves identically to the original, so no test can kill it. If you have
tried twice and concluded a survivor is genuinely unkillable, say so in your
final message rather than contorting the suite.

Stop by calling `finish` when survivors are gone or you can make no further
progress."""

CONTROL_SYSTEM = SHARED_BRIEF + """

You may revise your suite several times. After each submission you are told
whether it passes against the module and how many tests it contains. Use the
attempts to make the suite as thorough as you can.

Stop by calling `finish` when you are satisfied or can make no further progress."""


AGENT_TASK = """Write and iterate on a test suite for module `{module}.py`.

```python
{source}
```

You have at most {budget} submissions. Begin."""


WITNESS_PROMPT = """A single fault has been injected into this Python module. I need to know whether the
fault is detectable at all, or whether it produces a program that behaves identically to the original.

Module `{module}.py`, original:
```python
{source}
```

The injected fault, at line {lineno}:
  before:  {before}
  after:   {after}

Write a short Python program that imports `{module}` and prints something that would DIFFER between
the original module and the faulty one. Any observable difference counts: a different printed value,
or an exception in one version and not the other.

Requirements:
- Output ONLY Python source. No markdown fences, no explanation.
- The program must run to completion against the ORIGINAL module without crashing.
- Print the distinguishing value. Keep it under 15 lines.

If you are confident the fault cannot change observable behaviour under any input, output exactly:
EQUIVALENT{history}"""
