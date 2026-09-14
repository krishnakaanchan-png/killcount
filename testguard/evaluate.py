from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from killcount import mutate

from .cases import FrozenCase, Variant, digest
from .runner import Runner


def _counts(results: list[dict]) -> dict:
    detected = sum(result["verdict"] == "detected" for result in results)
    survived = sum(result["verdict"] == "survived" for result in results)
    return {"total": len(results), "detected": detected, "survived": survived,
            "inconclusive": len(results) - detected - survived,
            "detection_fraction": detected / len(results) if results else None}


def check_variant(case: FrozenCase, suite: str, variant: Variant, runner: Runner) -> dict:
    finding = {"id": variant.id, "kind": variant.kind, "partition": variant.partition,
               "requirement": variant.requirement, "authority": variant.authority,
               "reviewer": variant.reviewer, "review": variant.review, "reason": variant.reason,
               "source_hash": digest(variant.source), "contract_suite": variant.contract_suite,
               "contract_hash": digest(variant.contract_suite), "verdict": "unresolved"}
    if variant.review == "rejected":
        finding["verdict"] = "dismissed"
        return finding
    if variant.review != "approved":
        finding["detail"] = "A human must confirm the requirement and this reference change"
        return finding
    original = runner.run(case.module, case.source, variant.contract_suite)
    changed = runner.run(case.module, variant.source, variant.contract_suite)
    finding["contract_original"] = original.to_dict()
    finding["contract_changed"] = changed.to_dict()
    expected = {"fix": ("failed", "passed"), "refactor": ("passed", "passed"), "bug": ("passed", "failed")}
    if (original.status, changed.status) != expected[variant.kind]:
        finding["detail"] = "Contract execution does not establish the claimed change; review the reference"
        return finding
    candidate = runner.run(case.module, variant.source, suite)
    finding["candidate_changed"] = candidate.to_dict()
    confirmation = runner.run(case.module, variant.source, suite)
    finding["candidate_confirmation"] = confirmation.to_dict()
    if candidate.status != confirmation.status:
        finding["verdict"] = "inconclusive"
        finding["detail"] = "Candidate behavior on the reference change was not repeatable"
        return finding
    if candidate.status not in {"passed", "failed"}:
        finding["verdict"] = "inconclusive"
    elif variant.kind == "bug":
        finding["verdict"] = "caught_historical_bug" if candidate.status == "failed" else "missed_historical_bug"
    elif variant.kind == "fix":
        finding["verdict"] = "bug_preserved" if candidate.status == "failed" else "accepted_fix"
    else:
        finding["verdict"] = "refactor_rejected" if candidate.status == "failed" else "accepted_refactor"
    return finding


def assess(case: FrozenCase, suite: str, runner: Runner, *, phase: str = "feedback", workers: int = 4) -> dict:
    if phase not in {"feedback", "final"}:
        raise ValueError("Assessment phase must be feedback or final")
    if not 1 <= workers <= 8:
        raise ValueError("Workers must be between 1 and 8")
    clean = [runner.run(case.module, case.source, suite, coverage=True)]
    if clean[0].passed:
        clean.append(runner.run(case.module, case.source, suite))
    valid = len(clean) == 2 and all(result.passed for result in clean)
    report = {"schema_version": 1, "product": "TestGuard", "phase": phase,
              "created_at": datetime.now(timezone.utc).isoformat(), "case_hash": case.fingerprint,
              "module": case.module, "source_hash": digest(case.source), "suite_hash": digest(suite),
              "source_revision": case.source_revision, "origin": case.origin, "runner": runner.identity,
              "clean": [result.to_dict() for result in clean], "valid": valid,
              "decision": "invalid", "faults": {}, "mutations": [], "variants": [],
              "minimum_detection": case.minimum_detection,
              "limitations": ["Mutation results cover this frozen sample, not all possible defects.",
                              "Reviewed reference changes establish scoped expectations, not semantic equivalence.",
                              "Two passing executions reduce but do not eliminate flakiness risk."]}
    if not runner.identity.get("isolated"):
        report["limitations"].append("Local execution was explicitly selected and is not a security sandbox.")
    if not valid:
        report["decision"] = "inconclusive" if clean[0].status in {"passed", "timeout", "infrastructure_error"} else "invalid"
        return report
    selected = [spec for spec in case.mutations if phase == "final" or spec["partition"] == "feedback"]

    def check(spec: dict) -> dict:
        source = mutate.apply_spec(case.source, spec)
        result = runner.run(case.module, source, suite) if source is not None else None
        verdict = "inconclusive"
        confirmation = None
        if result and result.passed:
            verdict = "survived"
        elif result and result.status == "failed":
            confirmation = runner.run(case.module, source, suite)
            verdict = "detected" if confirmation.status == "failed" else "inconclusive"
        return {"id": spec["id"], "lineno": spec["lineno"], "op": spec["op"],
                "before": spec["before"], "after": spec["after"], "partition": spec["partition"],
                "verdict": verdict, "execution": result.to_dict() if result else None,
                "confirmation": confirmation.to_dict() if confirmation else None}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        report["mutations"] = list(pool.map(check, selected))
    partitions = ("feedback", "holdout") if phase == "final" else ("feedback",)
    report["faults"] = {partition: _counts([result for result in report["mutations"]
                                          if result["partition"] == partition]) for partition in partitions}
    report["variants"] = [check_variant(case, suite, variant, runner) for variant in case.variants
                          if phase == "final" or variant.partition == "feedback"]
    verdicts = [finding["verdict"] for finding in report["variants"]]
    report["approved_change_rejection"] = {
        "rejected": sum(verdict in {"bug_preserved", "refactor_rejected"} for verdict in verdicts),
        "assessed": sum(verdict in {"bug_preserved", "refactor_rejected", "accepted_fix", "accepted_refactor"}
                        for verdict in verdicts),
        "unresolved": sum(verdict in {"unresolved", "inconclusive"} for verdict in verdicts)}
    if any(verdict in {"bug_preserved", "refactor_rejected", "missed_historical_bug"} for verdict in verdicts):
        report["decision"] = "blocked"
    elif (not report["approved_change_rejection"]["assessed"]
          or any(verdict in {"unresolved", "inconclusive"} for verdict in verdicts)) or any(
        counts["inconclusive"] or counts["detection_fraction"] is None or counts["detection_fraction"] < case.minimum_detection
        for counts in report["faults"].values()
    ):
        report["decision"] = "review_required"
    else:
        report["decision"] = "meets_policy" if phase == "final" else "feedback_ready"
    if not report["approved_change_rejection"]["assessed"]:
        report["limitations"].append("No approved fix or refactor was assessed; change acceptance remains unmeasured.")
    return report


def agent_feedback(report: dict) -> dict:
    if report["phase"] != "feedback":
        raise ValueError("Final evaluation must never enter the agent feedback channel")
    return {"valid": report["valid"], "decision": report["decision"], "faults": report["faults"],
            "clean": [{"status": result["status"], "output": result["output"][-2500:]} for result in report["clean"]],
            "survivors": [{key: result[key] for key in ("id", "lineno", "op", "before", "after", "verdict")}
                          for result in report["mutations"] if result["verdict"] != "detected"][:25],
            "contracts": [{key: finding[key] for key in ("id", "requirement", "authority", "verdict")}
                          for finding in report["variants"]]}