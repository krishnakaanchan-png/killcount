import json
import tempfile
import unittest
from pathlib import Path

from testguard.cases import freeze
from testguard.runner import RunResult
from testguard.store import Store


class PassingRunner:
    identity = {"mode": "fake", "isolated": True}

    def run(self, *args, **kwargs):
        return RunResult("passed", tests=1)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.store = Store(self.temporary.name, PassingRunner())
        self.case = freeze("sample", "def plus(value):\n    if value < 0:\n        return 0\n    return value + 1\n", max_mutants=8)
        self.run_id = self.store.start(self.case, budget=1)["id"]

    def test_submission_budget_is_enforced_before_execution(self):
        self.store.submit(self.run_id, "suite")
        with self.assertRaisesRegex(ValueError, "budget"):
            self.store.submit(self.run_id, "new suite")

    def test_finalization_locks_the_suite_and_closes_feedback(self):
        result = self.store.finalize(self.run_id, "suite")
        self.assertEqual(self.store.finalize(self.run_id, "suite"), result)
        with self.assertRaisesRegex(ValueError, "different"):
            self.store.finalize(self.run_id, "other")
        with self.assertRaisesRegex(ValueError, "feedback"):
            self.store.submit(self.run_id, "suite")

    def test_hidden_mutation_cannot_be_investigated(self):
        hidden = next(spec for spec in self.case.mutations if spec["partition"] == "holdout")
        with self.assertRaisesRegex(ValueError, "Unknown feedback"):
            self.store.witness(self.run_id, hidden["id"], "suite")

    def test_frozen_case_tampering_is_detected(self):
        path = self.store.directory(self.run_id) / "case.json"
        data = json.loads(path.read_text())
        data["source"] += "\nextra = True"
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.load(self.run_id)

    def test_event_chain_is_verifiable(self):
        self.store.submit(self.run_id, "suite")
        self.store.finalize(self.run_id, "suite")
        self.assertTrue(self.store.verify_events(self.run_id))

    def test_run_ids_cannot_traverse_paths(self):
        with self.assertRaises(ValueError):
            self.store.directory("../private")

    def test_final_report_tampering_cannot_change_ci_decision(self):
        self.store.finalize(self.run_id, "suite")
        path = self.store.directory(self.run_id) / "report.json"
        report = json.loads(path.read_text())
        report["decision"] = "meets_policy"
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.report(self.run_id)

    def test_final_suite_tampering_is_detected(self):
        self.store.finalize(self.run_id, "suite")
        (self.store.directory(self.run_id) / "final-suite.py").write_text("different suite")
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.report(self.run_id)

    def test_reviews_do_not_rewrite_measured_results(self):
        before = self.store.finalize(self.run_id, "suite")
        finding = before["mutations"][0]["id"]
        self.store.review(self.run_id, finding, reviewer="engineer", decision="dismissed",
                          comment="Reviewed for the pilot", review_seconds=45)
        self.assertEqual(self.store.report(self.run_id), before)
        self.assertTrue(self.store.verify_events(self.run_id))