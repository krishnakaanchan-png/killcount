from __future__ import annotations

import csv
import io
import json

from .store import Store


def markdown(report: dict) -> str:
    lines = [f"# TestGuard: {report['module']}", "", f"**Decision: {report['decision'].replace('_', ' ')}**", "",
             f"Phase: {report['phase']}. Source revision: `{report['source_revision']}`.",
             f"Suite SHA-256: `{report['suite_hash']}`.", "",
             "| Dimension | Result |", "|---|---|",
             f"| Original suite | {'Passed twice' if report['valid'] else 'Invalid or unstable'} |"]
    for partition, counts in report["faults"].items():
        lines.append(f"| {partition.title()} fault detection | {counts['detected']}/{counts['total']}; "
                     f"{counts['inconclusive']} inconclusive |")
    changes = report.get("approved_change_rejection", {})
    lines.append(f"| Approved changes rejected | {changes.get('rejected', 0)}/{changes.get('assessed', 0)} assessed |")
    lines.append(f"| Unresolved contracts | {changes.get('unresolved', 0)} |")
    lines += ["", "## Contract Findings", ""]
    for finding in report["variants"]:
        requirement = finding["requirement"].replace("\n", " ")
        lines.append(f"- **{finding['verdict'].replace('_', ' ')}**: {requirement}")
    lines += ["", "## Scope", "", report["origin"], ""]
    lines.extend(f"- {limitation}" for limitation in report["limitations"])
    return "\n".join(lines) + "\n"


def sarif(report: dict) -> dict:
    results = []
    for finding in report["variants"]:
        if finding["verdict"] in {"accepted_fix", "accepted_refactor", "caught_historical_bug", "dismissed"}:
            continue
        results.append({"ruleId": "TG002", "level": "error" if finding["verdict"] in {"bug_preserved", "refactor_rejected"} else "warning",
                        "message": {"text": f"{finding['verdict']}: {finding['requirement']}"},
                        "partialFingerprints": {"testguardFinding": finding["id"]}})
    for mutation in report["mutations"]:
        if mutation["verdict"] == "detected":
            continue
        results.append({"ruleId": "TG001", "level": "warning", "message": {
            "text": f"{mutation['verdict']}: {mutation['before']} -> {mutation['after']} (source line {mutation['lineno']})"},
            "partialFingerprints": {"testguardFinding": mutation["id"]}})
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json", "runs": [{
        "tool": {"driver": {"name": "TestGuard", "version": "0.2.0", "rules": [
            {"id": "TG001", "shortDescription": {"text": "Undetected or inconclusive mutation"}},
            {"id": "TG002", "shortDescription": {"text": "Contract or approved-change conflict"}}]}},
        "results": results, "properties": {"suite_hash": report["suite_hash"], "case_hash": report["case_hash"],
                                           "decision": report["decision"], "phase": report["phase"]}}]}


def foundry_result(report: dict, metric: str = "fault_detection") -> dict:
    if metric not in {"fault_detection", "approved_change_acceptance", "policy"}:
        raise ValueError("Unknown evaluator metric")
    if report["phase"] != "final" or not report["valid"]:
        return {"schema_version": "0.0.1", "score": None, "status": "error", "passed": None,
                "error": {"code": "INVALID_EVIDENCE", "message": "A valid finalized evaluation is required"}}
    if metric == "fault_detection":
        counts = report["faults"]["holdout"]
        score = counts["detection_fraction"] if not counts["inconclusive"] else None
        passed = score >= report["minimum_detection"] if score is not None else None
    elif metric == "approved_change_acceptance":
        counts = report.get("approved_change_rejection", {})
        total = counts.get("assessed", 0)
        score = 1 - counts["rejected"] / total if total and not counts.get("unresolved") else None
        passed = score == 1 if score is not None else None
    else:
        score = report["decision"] == "meets_policy"
        passed = score
    return {"schema_version": "0.0.1", "score": score, "passed": passed,
            "status": "completed" if score is not None else "skipped",
            "reason": f"{metric}: {report['decision']}; see the independent evidence dimensions",
            "properties": {"run_id": report.get("run_id"), "suite_hash": report["suite_hash"],
                           "case_hash": report["case_hash"], "metric": metric}}


def pilot_summary(store: Store) -> dict:
    decisions = []
    excluded_demonstration_runs = 0
    for metadata in store.list_runs():
        if metadata["label"].startswith("Curated:"):
            excluded_demonstration_runs += 1
            continue
        path = store.directory(metadata["id"]) / "reviews.json"
        if not path.exists():
            continue
        latest = {}
        for row in json.loads(path.read_text(encoding="utf-8")):
            latest[(row["finding_id"], row["reviewer"])] = row
        decisions.extend({"run_id": metadata["id"], "label": metadata["label"], **row} for row in latest.values())
    durations = [row["review_seconds"] for row in decisions if row["review_seconds"] is not None]
    return {"reviewed_findings": len(decisions), "accepted": sum(row["decision"] == "accepted" for row in decisions),
            "dismissed": sum(row["decision"] == "dismissed" for row in decisions),
            "needs_changes": sum(row["decision"] == "needs_changes" for row in decisions),
            "mean_review_seconds": sum(durations) / len(durations) if durations else None,
            "reviewers": len({row["reviewer"] for row in decisions}), "reviews": decisions,
            "excluded_demonstration_runs": excluded_demonstration_runs,
            "limitation": "Self-reported pilot observations; no time-savings or customer-adoption claim without a matched baseline."}


def pilot_csv(summary: dict) -> str:
    output = io.StringIO(newline="")
    columns = ["run_id", "label", "finding_id", "reviewer", "decision", "review_seconds", "comment", "at"]
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    for row in summary["reviews"]:
        safe = {key: ("'" + value if isinstance(value, str) and value.startswith(("=", "+", "-", "@")) else value)
                for key, value in row.items()}
        writer.writerow(safe)
    return output.getvalue()