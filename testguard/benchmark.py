from __future__ import annotations

import json
import random
import statistics
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .agent import generate
from .azure import AzureConfig, AzureModel
from .cases import digest, freeze, load_project
from .store import Store, write_json


class _ComparisonInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class GenerationProvenance(_ComparisonInput):
    product: str = Field(min_length=1, max_length=160)
    workflow: str = Field(min_length=1, max_length=500)
    model: str | None
    version: str | None = None
    feedback: Literal["none", "test-results", "coverage", "mutation", "two-sided", "not-recorded"]
    holdout_access: Literal["not-exposed", "exposed", "unknown"]
    submission_budget: int | None = Field(default=None, ge=1, le=100)
    submissions_used: int | None = Field(default=None, ge=0, le=100)
    estimated_cost_usd: float | None = Field(default=None, ge=0)
    recording_path: str | None = None


class RecordedSuite(_ComparisonInput):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    suite_path: str = Field(min_length=1, max_length=500)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    repeat: int = Field(default=0, ge=0, le=9)
    generation: GenerationProvenance


class RecordedWorkload(_ComparisonInput):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    project_path: str = Field(min_length=1, max_length=500)
    suites: list[RecordedSuite] = Field(min_length=2, max_length=100)


class RecordedComparison(_ComparisonInput):
    schema_version: Literal[1]
    language: Literal["python"]
    evidence_kind: Literal["recorded", "curated"]
    label: str = Field(min_length=1, max_length=250)
    reference: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    workloads: list[RecordedWorkload] = Field(min_length=1, max_length=20)


def load_recorded_comparison(path: Path, workspace: Path | None = None) -> tuple[RecordedComparison, list[dict]]:
    path = path.resolve()
    root = (workspace or Path.cwd()).resolve()

    def read(relative: str, limit: int = 250_000) -> tuple[Path, str]:
        selected = (path.parent / relative).resolve()
        if not selected.is_relative_to(root) or not selected.is_file():
            raise ValueError(f"Comparison input is outside the workspace or missing: {relative}")
        if selected.stat().st_size > limit:
            raise ValueError(f"Comparison input exceeds {limit} bytes: {relative}")
        return selected, selected.read_text(encoding="utf-8")

    _, text = read(str(path), limit=1_000_000)
    specification = RecordedComparison.model_validate_json(text)
    workload_ids = [workload.id for workload in specification.workloads]
    if len(set(workload_ids)) != len(workload_ids):
        raise ValueError("Comparison workload IDs must be unique")
    prepared = []
    for workload in specification.workloads:
        project, _ = read(workload.project_path)
        case, _ = load_project(project, root)
        source_hash = digest(case.source)
        seen = set()
        cohorts = defaultdict(set)
        candidates = []
        for candidate in workload.suites:
            key = (candidate.repeat, candidate.id)
            if key in seen:
                raise ValueError("A workload cannot repeat the same candidate ID and trial")
            seen.add(key)
            cohorts[candidate.repeat].add(candidate.id)
            if candidate.source_sha256 != source_hash:
                raise ValueError(f"Source hash mismatch for {workload.id}/{candidate.id}; compare suites for the same revision")
            generation = candidate.generation
            if (generation.submission_budget is not None and generation.submissions_used is not None
                    and generation.submissions_used > generation.submission_budget):
                raise ValueError("Recorded submissions exceed the declared generation budget")
            _, suite = read(candidate.suite_path)
            if not suite.strip():
                raise ValueError("Recorded suites must not be empty")
            recording = None
            if generation.recording_path:
                _, content = read(generation.recording_path, limit=2_000_000)
                if not content.strip():
                    raise ValueError("Generation recordings must not be empty")
                recording = {"content": content, "sha256": digest(content)}
            candidates.append({"metadata": candidate.model_dump(), "source": suite,
                               "suite_sha256": digest(suite), "recording": recording})
        if any(specification.reference not in ids or len(ids) < 2 for ids in cohorts.values()):
            raise ValueError("Every trial requires the reference suite and at least one alternative")
        prepared.append({"id": workload.id, "case": case, "candidates": candidates})
    return specification, prepared


def mutation_only_policy(report: dict) -> str:
    if not report["valid"]:
        return report["decision"]
    partitions = [report["faults"].get(name) for name in ("feedback", "holdout")]
    if any(not counts or counts["inconclusive"] or counts["detection_fraction"] is None for counts in partitions):
        return "inconclusive"
    return "meets_threshold" if all(counts["detection_fraction"] >= report["minimum_detection"]
                                    for counts in partitions) else "review_required"


def summarize_recorded_comparison(rows: list[dict], reference: str, evidence_kind: str) -> dict:
    cohorts = defaultdict(dict)
    for row in rows:
        cohorts[(row["workload"], row["repeat"])][row["candidate"]] = row
    comparisons = []
    for (workload, repetition), candidates in sorted(cohorts.items()):
        baseline = candidates.get(reference)
        if baseline is None:
            continue
        for candidate_id, candidate in sorted(candidates.items()):
            if candidate_id == reference:
                continue
            comparable = (baseline.get("valid", False) and candidate.get("valid", False)
                          and baseline.get("holdout_detection") is not None and candidate.get("holdout_detection") is not None
                          and baseline["case_hash"] == candidate["case_hash"])
            costs = [row["generation"]["estimated_cost_usd"] for row in (baseline, candidate)]
            budgets = [row["generation"]["submission_budget"] for row in (baseline, candidate)]
            models = [row["generation"]["model"] for row in (baseline, candidate)]
            unseen_declared = evidence_kind == "recorded" and all(
                row["generation"]["holdout_access"] == "not-exposed" and row["recording_sha256"]
                for row in (baseline, candidate))
            comparisons.append({"workload": workload, "repeat": repetition, "reference": reference,
                                "candidate": candidate_id, "case_hash": candidate["case_hash"],
                                "evaluable_pair": bool(comparable),
                                "holdout_detection_delta": candidate["holdout_detection"] - baseline["holdout_detection"] if comparable else None,
                                "reference_changes": baseline.get("approved_change_rejection"),
                                "candidate_changes": candidate.get("approved_change_rejection"),
                                "matched_submission_budget": budgets[0] == budgets[1] if all(value is not None for value in budgets) else None,
                                "same_reported_model": models[0] == models[1] if all(models) else None,
                                "declared_generation_cost_delta_usd": costs[1] - costs[0] if all(value is not None for value in costs) else None,
                                "holdout_interpretation": "operator_declared_unseen_with_recording" if unseen_declared else "diagnostic_only"})
    return {"scheduled_suites": len(rows), "completed_suites": sum(row["status"] == "completed" for row in rows),
            "errors": sum(row["status"] == "error" for row in rows),
            "mutation_passes_blocked_by_two_sided_checks": sum(row.get("mutation_only_policy") == "meets_threshold"
                                                              and row.get("two_sided_policy") == "blocked" for row in rows),
            "paired_comparisons": comparisons,
            "limitations": ["This compares supplied Python suite artifacts, not a live run of their declared generators.",
                            "Generator, model, budget, cost, and holdout access are operator-supplied provenance, not independently verified.",
                            "Previously exposed or unknown holdouts support diagnostic measurements only, not unseen-generalization claims.",
                            "A shared frozen case does not establish equal generation effort or causal superiority.",
                            "Mutation-only policy uses TestGuard's Python mutations; it is not a Stryker.NET result or a C# comparison."]}


def render_recorded_comparison(result: dict) -> str:
    def cell(value) -> str:
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "&#124;").replace("`", "&#96;").replace("\n", " ").replace("\r", " ")

    def ratio(counts: dict | None) -> str:
        if not counts:
            return "Not measured"
        return f"{counts['detected']}/{counts['total']} ({counts['inconclusive']} inconclusive)"

    lines = ["# TestGuard: Recorded-Suite Comparison", "", cell(result["label"]), "",
             f"Language: **Python**. Evidence: **{result['evidence_kind']}**. Reference: **{cell(result['reference'])}**.",
             "No model API calls were made by this comparison. Generator identities below are supplied provenance.", "",
             "| Workload / Trial | Candidate | Feedback faults | Held-out faults | Mutation-only policy | Two-sided policy | Approved changes rejected |",
             "|---|---|---|---|---|---|---|"]
    for row in result["trials"]:
        changes = row.get("approved_change_rejection")
        rejection = f"{changes['rejected']}/{changes['assessed']}; {changes['unresolved']} unresolved" if changes else "Not measured"
        lines.append(f"| {cell(row['workload'])} / {row['repeat']} | {cell(row['candidate'])} | "
                     f"{ratio(row.get('faults', {}).get('feedback'))} | {ratio(row.get('faults', {}).get('holdout'))} | "
                     f"{cell(row.get('mutation_only_policy', 'Not measured'))} | {cell(row.get('two_sided_policy', row.get('error', 'Not measured')))} | {rejection} |")
    lines += ["", "## Generation Provenance", "",
              "| Candidate / Trial | Product | Workflow | Model | Generation feedback | Budget / Used | Holdout access |",
              "|---|---|---|---|---|---|---|"]
    for row in result["trials"]:
        generation = row["generation"]
        budget = generation["submission_budget"] if generation["submission_budget"] is not None else "Unknown"
        used = generation["submissions_used"] if generation["submissions_used"] is not None else "Unknown"
        lines.append(f"| {cell(row['candidate'])} / {row['repeat']} | {cell(generation['product'])} | {cell(generation['workflow'])} | "
                     f"{cell(generation['model'] or 'Not reported')} | {generation['feedback']} | {budget} / {used} | {generation['holdout_access']} |")
    lines += ["", "## Interpretation", ""]
    for comparison in result["summary"]["paired_comparisons"]:
        delta = comparison["holdout_detection_delta"]
        difference = f"{delta * 100:+.1f} percentage points" if delta is not None else "not comparable"
        lines.append(f"- {cell(comparison['workload'])}, trial {comparison['repeat']}: {cell(comparison['candidate'])} versus "
                     f"{cell(comparison['reference'])}: {difference}. Holdout interpretation: {comparison['holdout_interpretation']}.")
    lines += ["", *[f"- {limitation}" for limitation in result["summary"]["limitations"]], "",
              f"Comparison ID: `{result['comparison_id']}`.",
              f"Frozen input SHA-256: `{result['input_sha256']}`.",
              "Per-suite finalized reports, hashes, and execution evidence are retained in the run store."]
    return "\n".join(lines) + "\n"


def compare_recorded_suites(path: Path, store: Store, *, workspace: Path | None = None) -> dict:
    specification, workloads = load_recorded_comparison(path, workspace)
    identifier = uuid.uuid4().hex[:12]
    destination = store.root / "comparisons" / identifier
    frozen_inputs = {"specification": specification.model_dump(), "workloads": [
        {"id": workload["id"], "case": workload["case"].to_dict(), "candidates": workload["candidates"]}
        for workload in workloads]}
    result = {"schema_version": 1, "comparison_id": identifier, "label": specification.label,
              "language": "python", "evidence_kind": specification.evidence_kind, "reference": specification.reference,
              "input_sha256": digest(json.dumps(frozen_inputs, sort_keys=True)), "trials": [],
              "result_path": str(destination / "comparison.json"), "markdown_path": str(destination / "summary.md")}
    write_json(destination / "inputs.json", frozen_inputs)
    for workload in workloads:
        case = workload["case"]
        for candidate in workload["candidates"]:
            metadata = candidate["metadata"]
            row = {"workload": workload["id"], "repeat": metadata["repeat"], "candidate": metadata["id"],
                   "generation": metadata["generation"], "case_hash": case.fingerprint, "source_hash": digest(case.source),
                   "suite_hash": candidate["suite_sha256"], "status": "error",
                   "recording_sha256": candidate["recording"]["sha256"] if candidate["recording"] else None,
                   "holdout_detection": None}
            try:
                prefix = "Curated:" if specification.evidence_kind == "curated" else "Recorded suite:"
                run = store.start(case, candidate["source"], budget=1,
                                  label=f"{prefix} {metadata['generation']['product']} / {metadata['id']}")
                row["run_id"] = run["id"]
                store.event(run["id"], "imported_suite", {"comparison_id": identifier, "input_sha256": result["input_sha256"],
                                                          "generation": metadata["generation"], "suite_hash": candidate["suite_sha256"]})
                report = store.finalize(run["id"], candidate["source"])
                holdout = report["faults"].get("holdout")
                row.update({"status": "completed", "valid": report["valid"], "runner": report["runner"],
                            "faults": report["faults"], "mutation_only_policy": mutation_only_policy(report),
                            "two_sided_policy": report["decision"],
                            "approved_change_rejection": report.get("approved_change_rejection"),
                            "historical_bugs_detected": sum(finding["verdict"] == "caught_historical_bug" for finding in report["variants"]),
                            "historical_bugs_missed": sum(finding["verdict"] == "missed_historical_bug" for finding in report["variants"]),
                            "holdout_detection": holdout["detection_fraction"] if report["valid"] and holdout and not holdout["inconclusive"] else None})
            except Exception as error:
                row["error"] = type(error).__name__
            result["trials"].append(row)
            result["summary"] = summarize_recorded_comparison(result["trials"], specification.reference, specification.evidence_kind)
            write_json(destination / "comparison.json", result)
            (destination / "summary.md").write_text(render_recorded_comparison(result), encoding="utf-8")
    return result


def summarize_trials(trials: list[dict]) -> dict:
    groups = defaultdict(list)
    for trial in trials:
        groups[(trial["deployment"], trial["arm"])].append(trial)
    summary = []
    for (deployment, arm), rows in sorted(groups.items()):
        scores = [row["holdout_detection"] for row in rows if row.get("holdout_detection") is not None]
        known_costs = [row["estimated_cost_usd"] for row in rows if row.get("estimated_cost_usd") is not None]
        summary.append({"deployment": deployment, "arm": arm, "scheduled": len(rows), "evaluable": len(scores),
                        "failed_or_inconclusive": len(rows) - len(scores),
                        "mean_holdout_detection": statistics.fmean(scores) if scores else None,
                        "min_holdout_detection": min(scores) if scores else None,
                        "max_holdout_detection": max(scores) if scores else None,
                        "approved_changes_rejected": sum(row.get("changes_rejected", 0) for row in rows),
                        "approved_changes_assessed": sum(row.get("changes_assessed", 0) for row in rows),
                        "estimated_cost_usd": sum(known_costs) if len(known_costs) == len(rows) else None})
    paired = []
    for deployment in sorted({trial["deployment"] for trial in trials}):
        values = defaultdict(dict)
        for trial in trials:
            if trial["deployment"] == deployment and trial.get("holdout_detection") is not None:
                values[(trial["project"], trial["repeat"])][trial["arm"]] = trial["holdout_detection"]
        case_deltas = defaultdict(list)
        for (project, _), arms in values.items():
            if "baseline" in arms and "testguard" in arms:
                case_deltas[project].append(arms["testguard"] - arms["baseline"])
        deltas = [statistics.fmean(values) for values in case_deltas.values()]
        interval = None
        if len(deltas) >= 2:
            randomizer = random.Random(719)
            samples = sorted(statistics.fmean(randomizer.choices(deltas, k=len(deltas))) for _ in range(2000))
            interval = [samples[49], samples[1949]]
        paired.append({"deployment": deployment, "independent_projects": len(deltas),
                       "mean_paired_gain": statistics.fmean(deltas) if deltas else None,
                       "case_bootstrap_95_percent": interval,
                       "basis": "Project-cluster bootstrap on paired evaluable runs; omitted below two projects"})
    return {"arms": summary, "paired_comparisons": paired,
            "limitations": ["Descriptive results apply to the frozen projects and supplied deployments.",
                            "Failures and unmeasured costs remain explicit, not silently removed.",
                            "Historical public fixes may have been present in model training data."]}


def run_benchmark(manifest_path: Path, store: Store, *, repeats: int = 3, budget: int = 6,
                  arms: list[str] | None = None, deployments: list[str] | None = None) -> dict:
    if not 1 <= repeats <= 10:
        raise ValueError("Repeats must be between 1 and 10")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    projects = data["projects"]
    if not projects or len(projects) > 100:
        raise ValueError("A benchmark requires between 1 and 100 project files")
    config = AzureConfig.from_env()
    selected_arms = arms or ["baseline", "control", "coverage", "mutation", "testguard"]
    if not set(selected_arms) <= {"baseline", "control", "coverage", "mutation", "testguard"}:
        raise ValueError("Invalid benchmark arm")
    trials = []
    destination = store.root / "benchmark.json"
    for deployment in deployments or [config.deployment]:
        model = AzureModel(AzureConfig(config.endpoint, deployment, config.reasoning_effort))
        try:
            for project in projects:
                path = (manifest_path.parent / project).resolve()
                if not path.is_relative_to(Path.cwd().resolve()):
                    raise ValueError("Benchmark project is outside the workspace")
                original, initial = load_project(path, Path.cwd())
                for repetition in range(repeats):
                    case = freeze(original.module, original.source, variants=original.variants,
                                  seed=f"{data.get('seed', 'testguard-benchmark-v1')}:{repetition}",
                                  max_mutants=max(1, len(original.mutations)), source_revision=original.source_revision,
                                  origin=original.origin, minimum_detection=original.minimum_detection)
                    for arm in selected_arms:
                        row = {"project": project, "repeat": repetition, "deployment": deployment, "arm": arm,
                               "case_hash": case.fingerprint}
                        try:
                            result = generate(store, case, arm=arm, budget=budget, initial_suite=initial, model=model)
                            report = result["report"]
                            counts = report["faults"].get("holdout", {})
                            changes = report.get("approved_change_rejection", {})
                            row.update({"run_id": result["run_id"], "decision": report["decision"],
                                        "holdout_detection": counts.get("detection_fraction") if not counts.get("inconclusive") else None,
                                        "changes_rejected": changes.get("rejected", 0),
                                        "changes_assessed": changes.get("assessed", 0),
                                        "estimated_cost_usd": result["usage"]["estimated_cost_usd"]})
                        except Exception as error:
                            row["error"] = type(error).__name__
                        trials.append(row)
                        write_json(destination, {"trials": trials, "summary": summarize_trials(trials)})
        finally:
            model.close()
    return {"trials": trials, "summary": summarize_trials(trials)}