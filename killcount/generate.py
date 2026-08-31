"""Baseline and agent test-suite generators."""
from __future__ import annotations

import re
from pathlib import Path

import anthropic

from . import prompts
from .client import DEFAULT_MODEL, FALLBACK_BETA, Capabilities, load_or_probe, make_client, request_kwargs
from .harness import evaluate, SuiteResult
from .trajectory import Trajectory

MODEL = DEFAULT_MODEL
MAX_TOKENS = 16000

TOOLS = [
    {
        "name": "submit_tests",
        "description": (
            "Submit a complete pytest test file. It is run against the unmutated module "
            "first; if it passes, it is then run against every injected fault. Returns the "
            "mutation score and the faults your suite failed to detect."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Complete Python source of the test file."}
            },
            "required": ["source"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "finish",
        "description": "Stop iterating. Call this when no survivors remain or you cannot make further progress.",
        "input_schema": {
            "type": "object",
            "properties": {
                "notes": {"type": "string", "description": "What you concluded, including any survivors you judged unkillable and why."}
            },
            "required": ["notes"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]


def strip_fences(text: str) -> str:
    text = text.strip()
    fence = re.match(r"^```(?:python)?\s*\n(.*?)\n```\s*$", text, re.DOTALL)
    return fence.group(1) if fence else text


def tools_for(caps: Capabilities) -> list[dict]:
    """Drop `strict` when the endpoint does not accept it."""
    if caps.strict_tools:
        return TOOLS
    return [{k: v for k, v in t.items() if k != "strict"} for t in TOOLS]


def _create(api, caps: Capabilities, **kwargs):
    """One API call, using only the parameters this endpoint accepts."""
    kwargs.update(request_kwargs(caps))
    if caps.fallbacks:
        try:
            return api.beta.messages.create(
                betas=[FALLBACK_BETA], fallbacks="default", **kwargs
            )
        except anthropic.APIStatusError as exc:
            if exc.status_code != 400:
                raise
    return api.messages.create(**kwargs)


def _format_feedback(result: SuiteResult, cap: int = 25, style: str = "diff") -> str:
    """style="diff" shows what each fault changed; style="lineno" shows only where."""
    if not result.clean_pass:
        return (
            "Your suite FAILED against the unmutated module, so no faults were run.\n"
            "Fix it so it passes as written before submitting again.\n\n"
            f"pytest output:\n{result.clean_output[-2500:]}"
        )
    lines = [
        f"Mutation score: {result.killed}/{result.total} = {result.score:.1%}",
        f"Line coverage: {result.line_coverage:.0f}%",
        f"Tests: {result.n_tests}",
    ]
    if not result.survivors:
        lines.append("\nNo survivors. Every injected fault was detected.")
        return "\n".join(lines)
    lines.append(f"\n{len(result.survivors)} fault(s) SURVIVED - your suite did not detect these:")
    for s in result.survivors[:cap]:
        if style == "lineno":
            lines.append(f"  line {s['lineno']}")
        else:
            lines.append(f"  line {s['lineno']:>3} [{s['op']}]  {s['before']}   ==>   {s['after']}")
    if len(result.survivors) > cap:
        lines.append(f"  ... and {len(result.survivors) - cap} more")
    return "\n".join(lines)


def _control_feedback(result: SuiteResult, submitted: int, budget: int) -> str:
    """Deliberately withholds every fault-level signal. Pass/fail and size only."""
    if not result.clean_pass:
        return ("Your suite FAILED against the module. Fix it so it passes as written.\n\n"
                f"pytest output:\n{result.clean_output[-2500:]}")
    return (f"Your suite passes. It contains {result.n_tests} tests with {result.n_asserts} assertions.\n"
            f"Submission {submitted} of {budget}.")


# --- baseline --------------------------------------------------------------


def run_baseline(module: str, source: str, traj_path: Path,
                 caps: Capabilities | None = None,
                 spec_clause: bool = True) -> tuple[str, SuiteResult, Trajectory]:
    """One prompt, one response, no tools and no feedback.

    `spec_clause=False` drops the paragraph telling the model to report a
    docstring that contradicts its code. That single paragraph is the variable
    the bug-ratification ablation isolates.
    """
    caps = caps or load_or_probe()
    api = make_client()
    arm = "baseline" if spec_clause else "baseline_no_spec_clause"
    traj = Trajectory(traj_path, {"arm": arm, "module": module, "model": MODEL,
                                  "capabilities": caps.to_dict()})
    template = prompts.BASELINE_PROMPT if spec_clause else prompts.BASELINE_PROMPT_NO_SPEC_CLAUSE
    prompt = template.format(module=module, source=source)
    traj.record("user", prompt)

    response = _create(
        api, caps,
        model=MODEL, max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )
    traj.record("assistant", response.content)
    traj.note_usage(response.usage)

    if response.stop_reason == "refusal":
        traj.record("refusal", {"stop_details": getattr(response, "stop_details", None)})
        return "", SuiteResult(module, False, 0, 0, 0), traj

    text = "".join(b.text for b in response.content if b.type == "text")
    suite = strip_fences(text)
    result = evaluate(module, suite)
    traj.record("evaluation", result.to_dict())
    traj.record("final", traj.summary())
    return suite, result, traj


# --- agent -----------------------------------------------------------------


def run_control(module: str, source: str, traj_path: Path, budget: int = 6,
                caps: Capabilities | None = None) -> tuple[str, SuiteResult, Trajectory]:
    """Same budget and same tool loop as the agent, but no mutation feedback.

    This is the control that matters. The agent differs from the baseline in two
    ways at once: it iterates, and it can see which faults survived. Without this
    arm there is no way to tell which of the two is doing the work.
    """
    return _loop(module, source, traj_path, budget, caps, arm="control")


def run_agent(module: str, source: str, traj_path: Path, budget: int = 6,
              caps: Capabilities | None = None) -> tuple[str, SuiteResult, Trajectory]:
    """Iterate against the mutation oracle until survivors are gone or budget runs out."""
    return _loop(module, source, traj_path, budget, caps, arm="agent")


def run_agent_lineno(module: str, source: str, traj_path: Path, budget: int = 6,
                     caps: Capabilities | None = None) -> tuple[str, SuiteResult, Trajectory]:
    """The agent, but survivors are reported as bare line numbers.

    Isolates how much of the oracle's value is in *locating* the gap versus
    *describing* it. The agent still knows exactly how many faults survived and
    on which lines - it just cannot see what each fault changed.
    """
    return _loop(module, source, traj_path, budget, caps, arm="agent_lineno")


def _loop(module: str, source: str, traj_path: Path, budget: int,
          caps: Capabilities | None, arm: str) -> tuple[str, SuiteResult, Trajectory]:
    caps = caps or load_or_probe()
    api = make_client()
    system = prompts.CONTROL_SYSTEM if arm == "control" else prompts.AGENT_SYSTEM
    traj = Trajectory(traj_path, {"arm": arm, "module": module, "model": MODEL, "budget": budget,
                                  "capabilities": caps.to_dict()})
    task = prompts.AGENT_TASK.format(module=module, source=source, budget=budget)
    traj.record("system", system)
    traj.record("user", task)

    messages = [{"role": "user", "content": task}]
    best_suite, best_result = "", SuiteResult(module, False, 0, 0, 0)
    submissions = 0

    while True:
        response = _create(
            api, caps,
            model=MODEL, max_tokens=MAX_TOKENS,
            system=system,
            tools=tools_for(caps),
            messages=messages,
        )
        traj.record("assistant", response.content)
        traj.note_usage(response.usage)

        if response.stop_reason == "refusal":
            traj.record("refusal", {"stop_details": getattr(response, "stop_details", None)})
            break
        if response.stop_reason == "end_turn":
            break

        calls = [b for b in response.content if b.type == "tool_use"]
        if not calls:
            break
        messages.append({"role": "assistant", "content": response.content})

        results = []
        stop = False
        for call in calls:
            traj.record("tool_call", {"name": call.name, "input": call.input})
            if call.name == "finish":
                traj.record("tool_result", {"name": "finish", "content": "acknowledged"})
                results.append({"type": "tool_result", "tool_use_id": call.id, "content": "Acknowledged."})
                stop = True
                continue

            suite = strip_fences(call.input.get("source", ""))
            submissions += 1
            result = evaluate(module, suite, with_coverage=(arm != "control"))
            if arm == "control":
                feedback = _control_feedback(result, submissions, budget)
            else:
                feedback = _format_feedback(result, style="lineno" if arm == "agent_lineno" else "diff")
            traj.record("tool_result", {
                "name": "submit_tests",
                "submission": submissions,
                "score": result.score,
                "clean_pass": result.clean_pass,
                "survivors": len(result.survivors),
                "content": feedback,
            })
            if result.clean_pass and result.score > best_result.score:
                best_suite, best_result = suite, result
            if submissions >= budget:
                feedback += "\n\nSubmission budget exhausted. Call `finish` now."
            results.append({"type": "tool_result", "tool_use_id": call.id, "content": feedback})

        messages.append({"role": "user", "content": results})
        if stop or submissions >= budget + 1:
            break

    traj.record("evaluation", best_result.to_dict())
    traj.record("final", traj.summary() | {"submissions": submissions})
    return best_suite, best_result, traj
