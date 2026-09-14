import copy
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from testguard.benchmark import compare_recorded_suites, load_recorded_comparison, mutation_only_policy, summarize_trials
from testguard.cases import digest
from testguard.history import import_pair
from testguard.runner import RunResult
from testguard.store import Store


class RecordedSuiteRunner:
    identity = {"isolated": True, "mode": "fixture"}

    def run(self, *args, **kwargs):
        return RunResult("passed", tests=1)


class BenchmarkTests(unittest.TestCase):
    def test_single_project_does_not_get_a_confidence_interval(self):
        trials = [{"deployment": "model", "project": "one", "repeat": 0, "arm": arm, "holdout_detection": score}
                  for arm, score in (("baseline", 0.5), ("testguard", 0.75))]
        summary = summarize_trials(trials)
        self.assertIsNone(summary["paired_comparisons"][0]["case_bootstrap_95_percent"])
        self.assertEqual(summary["paired_comparisons"][0]["mean_paired_gain"], 0.25)

    def test_failed_trials_remain_in_the_report(self):
        trials = [{"deployment": "model", "project": "one", "repeat": 0, "arm": "baseline", "error": "APIError"}]
        group = summarize_trials(trials)["arms"][0]
        self.assertEqual(group["scheduled"], 1)
        self.assertEqual(group["failed_or_inconclusive"], 1)
        self.assertIsNone(group["mean_holdout_detection"])
        self.assertIsNone(group["estimated_cost_usd"])

    def test_project_cluster_comparison_is_repeatable(self):
        trials = [{"deployment": "model", "project": project, "repeat": 0, "arm": arm, "holdout_detection": score}
                  for project in ("one", "two") for arm, score in (("baseline", 0.5), ("testguard", 0.75))]
        interval = summarize_trials(trials)["paired_comparisons"][0]["case_bootstrap_95_percent"]
        self.assertEqual(interval, [0.25, 0.25])

    def test_historical_import_rejects_paths_before_git(self):
        with patch("testguard.history.subprocess.run") as run:
            with self.assertRaises(ValueError):
                import_pair(Path.cwd(), "bad", "good", "../private.py", Path("contract.py"), Path("out"),
                            reviewer="reviewer", requirement="requirement", authority="reviewed change")
        run.assert_not_called()


class RecordedComparisonTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = "def increment(value):\n    if value < 0:\n        return 0\n    return value + 1\n"
        (self.root / "module.py").write_text(self.source, encoding="utf-8")
        (self.root / "first.py").write_text("import sample\ndef test_first(): assert sample.increment(1) == 2\n", encoding="utf-8")
        (self.root / "second.py").write_text("import sample\ndef test_second(): assert sample.increment(-1) == 0\n", encoding="utf-8")
        (self.root / "project.json").write_text(json.dumps({"module": "sample", "source_path": "module.py", "max_mutants": 8}), encoding="utf-8")
        provenance = {"product": "Curated fixture", "workflow": "Manually authored test fixture", "model": None,
                      "feedback": "not-recorded", "holdout_access": "exposed"}
        self.specification = {"schema_version": 1, "language": "python", "evidence_kind": "curated",
                              "label": "Synthetic validation", "reference": "initial", "workloads": [
            {"id": "sample", "project_path": "project.json", "suites": [
                {"id": "initial", "suite_path": "first.py", "source_sha256": digest(self.source), "generation": provenance},
                {"id": "alternative", "suite_path": "second.py", "source_sha256": digest(self.source), "generation": provenance}]}]}

    def save_manifest(self):
        path = self.root / "comparison.json"
        path.write_text(json.dumps(self.specification), encoding="utf-8")
        return path

    def test_recorded_suites_share_one_frozen_case_and_keep_provenance(self):
        with patch("testguard.benchmark.AzureModel") as model:
            specification, workloads = load_recorded_comparison(self.save_manifest(), self.root)
        model.assert_not_called()
        self.assertEqual(specification.language, "python")
        self.assertEqual(len(workloads), 1)
        self.assertEqual(len(workloads[0]["candidates"]), 2)
        self.assertEqual(workloads[0]["case"].source, self.source)
        candidate = workloads[0]["candidates"][0]
        self.assertEqual(candidate["suite_sha256"], digest(candidate["source"]))
        self.assertEqual(candidate["metadata"]["generation"]["product"], "Curated fixture")

    def test_mismatched_source_revision_is_rejected(self):
        self.specification["workloads"][0]["suites"][1]["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Source hash mismatch"):
            load_recorded_comparison(self.save_manifest(), self.root)

    def test_non_python_comparison_is_not_silently_relabelled(self):
        self.specification["language"] = "csharp"
        with self.assertRaisesRegex(ValueError, "python"):
            load_recorded_comparison(self.save_manifest(), self.root)

    def test_duplicate_candidate_trial_is_rejected(self):
        suites = self.specification["workloads"][0]["suites"]
        suites.append(copy.deepcopy(suites[0]))
        with self.assertRaisesRegex(ValueError, "same candidate"):
            load_recorded_comparison(self.save_manifest(), self.root)

    def test_each_trial_requires_a_matched_reference(self):
        self.specification["workloads"][0]["suites"][1]["repeat"] = 1
        with self.assertRaisesRegex(ValueError, "Every trial"):
            load_recorded_comparison(self.save_manifest(), self.root)

    def test_inputs_cannot_escape_the_workspace(self):
        self.specification["workloads"][0]["suites"][1]["suite_path"] = "../outside.py"
        with self.assertRaisesRegex(ValueError, "outside the workspace"):
            load_recorded_comparison(self.save_manifest(), self.root)

    def test_generator_identity_cannot_be_omitted(self):
        del self.specification["workloads"][0]["suites"][1]["generation"]
        with self.assertRaisesRegex(ValueError, "generation"):
            load_recorded_comparison(self.save_manifest(), self.root)

    def test_comparison_finalizes_existing_suites_without_calling_a_generator(self):
        store = Store(self.root / "runs", RecordedSuiteRunner())
        with patch("testguard.benchmark.AzureModel") as model, patch("testguard.benchmark.generate") as generate:
            result = compare_recorded_suites(self.save_manifest(), store, workspace=self.root)
        model.assert_not_called()
        generate.assert_not_called()
        self.assertEqual(result["summary"]["completed_suites"], 2)
        self.assertEqual(len({row["case_hash"] for row in result["trials"]}), 1)
        comparison = result["summary"]["paired_comparisons"][0]
        self.assertEqual(comparison["holdout_interpretation"], "diagnostic_only")
        self.assertIsNone(comparison["matched_submission_budget"])
        self.assertIsNone(comparison["declared_generation_cost_delta_usd"])
        frozen = Path(result["result_path"]).with_name("inputs.json")
        self.assertEqual(digest(json.dumps(json.loads(frozen.read_text()), sort_keys=True)), result["input_sha256"])
        self.assertIn("not a Stryker.NET result", Path(result["markdown_path"]).read_text())
        for row in result["trials"]:
            self.assertEqual(store.report(row["run_id"])["suite_hash"], row["suite_hash"])

    def test_all_inputs_are_validated_before_any_run_is_created(self):
        self.specification["workloads"][0]["suites"][1]["source_sha256"] = "0" * 64
        store = Store(self.root / "runs")
        with patch.object(store, "start") as start, self.assertRaises(ValueError):
            compare_recorded_suites(self.save_manifest(), store, workspace=self.root)
        start.assert_not_called()

    def test_failed_evaluation_is_retained_and_not_paired_as_a_win(self):
        store = Store(self.root / "runs")
        with patch.object(store, "finalize", side_effect=RuntimeError("worker failed")):
            result = compare_recorded_suites(self.save_manifest(), store, workspace=self.root)
        self.assertEqual(result["summary"]["errors"], 2)
        pair = result["summary"]["paired_comparisons"][0]
        self.assertFalse(pair["evaluable_pair"])
        self.assertIsNone(pair["holdout_detection_delta"])

    def test_mutation_only_policy_does_not_hide_the_separate_contract_decision(self):
        report = {"valid": True, "decision": "blocked", "minimum_detection": 0.8,
                  "faults": {partition: {"inconclusive": 0, "detection_fraction": 0.95}
                             for partition in ("feedback", "holdout")}}
        self.assertEqual(mutation_only_policy(report), "meets_threshold")
        self.assertEqual(report["decision"], "blocked")
        report["faults"]["holdout"]["inconclusive"] = 1
        self.assertEqual(mutation_only_policy(report), "inconclusive")

    def test_cli_preflight_requires_no_cloud_access_or_test_execution(self):
        from testguard.cli import main
        manifest = self.save_manifest()
        output = io.StringIO()
        with patch("pathlib.Path.cwd", return_value=self.root), patch.object(Store, "finalize") as finalize, \
                patch("testguard.benchmark.AzureModel") as model, contextlib.redirect_stdout(output):
            status = main(["--store", str(self.root / "runs"), "compare-suites", str(manifest), "--validate-only"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue())["suites"], 2)
        finalize.assert_not_called()
        model.assert_not_called()

    def test_cli_returns_failure_for_execution_errors_but_exports_results(self):
        from testguard.cli import main
        result = {"summary": {"errors": 1}, "trials": [{"status": "error"}]}
        output = self.root / "summary.json"
        with patch("testguard.benchmark.compare_recorded_suites", return_value=result):
            with contextlib.redirect_stdout(io.StringIO()):
                status = main(["--store", str(self.root / "runs"), "compare-suites", str(self.save_manifest()),
                               "--format", "json", "--out", str(output)])
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(output.read_text()), result)

    def test_suite_info_reports_the_same_source_hash_as_comparison_validation(self):
        from testguard.cli import main
        output = io.StringIO()
        with patch("pathlib.Path.cwd", return_value=self.root), contextlib.redirect_stdout(output):
            status = main(["--store", str(self.root / "runs"), "suite-info", str(self.root / "project.json"),
                           "--suite", str(self.root / "first.py")])
        self.assertEqual(status, 0)
        identity = json.loads(output.getvalue())
        self.assertEqual(identity["source_sha256"], digest(self.source))
        self.assertEqual(identity["execution"], "not started")

    def test_later_candidate_does_not_change_if_its_file_is_edited_during_evaluation(self):
        expected_suite = (self.root / "second.py").read_text(encoding="utf-8")
        store = Store(self.root / "runs", RecordedSuiteRunner())
        evaluate = store.finalize

        def finalize(run_id, suite):
            (self.root / "second.py").write_text("changed after comparison began", encoding="utf-8")
            return evaluate(run_id, suite)

        with patch.object(store, "finalize", side_effect=finalize):
            result = compare_recorded_suites(self.save_manifest(), store, workspace=self.root)
        self.assertEqual(result["trials"][1]["suite_hash"], digest(expected_suite))
        self.assertEqual(store.report(result["trials"][1]["run_id"])["suite_hash"], digest(expected_suite))

    def test_unequal_budgets_and_models_are_reported_without_unseen_claims(self):
        suites = self.specification["workloads"][0]["suites"]
        for candidate, budget, model in ((suites[0], 6, "model-a"), (suites[1], 3, "model-b")):
            candidate["generation"] = {**candidate["generation"], "submission_budget": budget,
                                       "model": model, "holdout_access": "unknown"}
        store = Store(self.root / "runs", RecordedSuiteRunner())
        result = compare_recorded_suites(self.save_manifest(), store, workspace=self.root)
        pair = result["summary"]["paired_comparisons"][0]
        self.assertFalse(pair["matched_submission_budget"])
        self.assertFalse(pair["same_reported_model"])
        self.assertEqual(pair["holdout_interpretation"], "diagnostic_only")