import tempfile
import unittest

from testguard.cases import freeze
from testguard.cli import parser
from testguard.exports import foundry_result, markdown, pilot_csv, pilot_summary, sarif
from testguard.runner import RunResult
from testguard.store import Store


class PassingRunner:
    identity = {"isolated": True}

    def run(self, *args, **kwargs):
        return RunResult("passed", tests=1)


class ExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(temporary.name, PassingRunner())
        case = freeze("sample", "def inc(value):\n    if value < 0:\n        return 0\n    return value + 1\n", max_mutants=8)
        run_id = self.store.start(case)["id"]
        self.report = self.store.finalize(run_id, "suite")

    def test_sarif_has_separate_rule_dimensions(self):
        exported = sarif(self.report)
        self.assertEqual(exported["version"], "2.1.0")
        self.assertEqual(len(exported["runs"][0]["tool"]["driver"]["rules"]), 2)

    def test_markdown_preserves_scope_and_suite_identity(self):
        output = markdown(self.report)
        self.assertIn(self.report["suite_hash"], output)
        self.assertIn("Holdout fault detection", output)

    def test_foundry_does_not_invent_unmeasured_acceptance(self):
        result = foundry_result(self.report, "approved_change_acceptance")
        self.assertEqual(result["status"], "skipped")
        self.assertIsNone(result["score"])

    def test_foundry_rejects_feedback_as_final_evidence(self):
        result = foundry_result({**self.report, "phase": "feedback"})
        self.assertEqual(result["status"], "error")

    def test_empty_pilot_does_not_claim_customer_outcomes(self):
        summary = pilot_summary(self.store)
        self.assertEqual(summary["reviewers"], 0)
        self.assertIsNone(summary["mean_review_seconds"])

    def test_curated_demo_reviews_are_excluded_from_pilot(self):
        case, _ = self.store.load(self.report["run_id"])
        run_id = self.store.start(case, label="Curated: verification")["id"]
        report = self.store.finalize(run_id, "suite")
        self.store.review(run_id, report["mutations"][0]["id"], reviewer="Synthetic reviewer",
                          decision="accepted", comment="Demo only", review_seconds=1)
        summary = pilot_summary(self.store)
        self.assertEqual(summary["reviewed_findings"], 0)
        self.assertEqual(summary["excluded_demonstration_runs"], 1)

    def test_csv_protects_against_formula_injection(self):
        row = {"run_id": "demo", "label": "demo", "finding_id": "finding", "reviewer": "reviewer", "decision": "accepted",
               "review_seconds": 1, "comment": "=UNTRUSTED()", "at": "now"}
        self.assertIn("'=UNTRUSTED()", pilot_csv({"reviews": [row]}))

    def test_cli_requires_explicit_generation_upload_consent(self):
        arguments = parser().parse_args(["generate", "project.json"])
        self.assertFalse(arguments.allow_code_upload)