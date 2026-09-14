import json
import unittest
from dataclasses import replace

from testguard.cases import Variant, freeze
from testguard.evaluate import agent_feedback, assess, check_variant
from testguard.runner import RunResult


SOURCE = "def pages(items, size):\n    if items == 0:\n        return 1\n    return items // size + 1\n"
FIXED = SOURCE.replace("items // size + 1", "(items + size - 1) // size")
CONTRACT = "import paging\ndef test_contract(): assert paging.pages(20, 10) == 2\n"


class FakeRunner:
    identity = {"mode": "fake", "isolated": True}

    def __init__(self, status="passed", candidate="passed"):
        self.status = status
        self.candidate = candidate
        self.calls = []

    def run(self, module, source, suite, **kwargs):
        self.calls.append((source, suite))
        if suite == CONTRACT:
            return RunResult("failed" if source == SOURCE else "passed", tests=1)
        return RunResult(self.status if source == SOURCE else self.candidate, tests=1)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.variant = Variant("ceiling", "fix", FIXED, CONTRACT, "20 items at 10 per page requires 2 pages",
                               "Reviewed pagination requirement", "test reviewer", "approved", "Arithmetic contract")
        self.case = freeze("paging", SOURCE, variants=[self.variant], max_mutants=20)

    def test_freeze_is_repeatable_and_splits_whole_locations(self):
        repeated = freeze("paging", SOURCE, variants=[self.variant], max_mutants=20)
        self.assertEqual(self.case.fingerprint, repeated.fingerprint)
        locations = {}
        for spec in self.case.mutations:
            locations.setdefault(spec["lineno"], set()).add(spec["partition"])
        self.assertTrue(all(len(partitions) == 1 for partitions in locations.values()))
        self.assertEqual({spec["partition"] for spec in self.case.mutations}, {"feedback", "holdout"})

    def test_invalid_suite_never_runs_mutations(self):
        runner = FakeRunner("failed")
        result = assess(self.case, "suite", runner)
        self.assertFalse(result["valid"])
        self.assertEqual(len(runner.calls), 1)
        self.assertEqual(result["mutations"], [])

    def test_feedback_does_not_disclose_holdouts(self):
        result = assess(self.case, "suite", FakeRunner())
        serialized = json.dumps(agent_feedback(result))
        self.assertNotIn("holdout", serialized)
        for spec in self.case.mutations:
            if spec["partition"] == "holdout":
                self.assertNotIn(spec["id"], serialized)

    def test_final_report_cannot_be_used_as_feedback(self):
        result = assess(self.case, "suite", FakeRunner(), phase="final")
        self.assertIn("holdout", result["faults"])
        with self.assertRaisesRegex(ValueError, "never"):
            agent_feedback(result)

    def test_high_detection_cannot_hide_bug_preservation(self):
        result = assess(self.case, "suite", FakeRunner(candidate="failed"), phase="final")
        self.assertEqual(result["decision"], "blocked")
        self.assertEqual(result["variants"][0]["verdict"], "bug_preserved")
        self.assertEqual(result["approved_change_rejection"]["rejected"], 1)

    def test_pending_contract_is_not_treated_as_truth(self):
        finding = check_variant(self.case, "suite", replace(self.variant, review="pending"), FakeRunner())
        self.assertEqual(finding["verdict"], "unresolved")
        self.assertNotIn("contract_changed", finding)

    def test_approved_fix_must_have_distinguishing_contract(self):
        finding = check_variant(self.case, "suite", replace(self.variant, contract_suite="non-distinguishing"), FakeRunner())
        self.assertEqual(finding["verdict"], "unresolved")

    def test_timeout_does_not_inflate_detection(self):
        case = replace(self.case, variants=[])
        result = assess(case, "suite", FakeRunner(candidate="timeout"), phase="final")
        self.assertEqual(result["decision"], "review_required")
        for counts in result["faults"].values():
            self.assertEqual(counts["detected"], 0)
            self.assertEqual(counts["total"], counts["inconclusive"])

    def test_approval_requires_provenance(self):
        with self.assertRaisesRegex(ValueError, "Approval requires"):
            replace(self.variant, reviewer="")

    def test_refactors_and_historical_bugs_have_opposite_expectations(self):
        scenarios = [("refactor", "passed", "passed", "passed", "accepted_refactor"),
                     ("refactor", "passed", "passed", "failed", "refactor_rejected"),
                     ("bug", "passed", "failed", "failed", "caught_historical_bug"),
                     ("bug", "passed", "failed", "passed", "missed_historical_bug")]
        for kind, original, changed, candidate, expected in scenarios:
            with self.subTest(kind=kind, candidate=candidate):
                outcomes = iter([original, changed, candidate, candidate])
                class SequenceRunner:
                    def run(self, *args, **kwargs):
                        return RunResult(next(outcomes), tests=1)
                result = check_variant(self.case, "suite", replace(self.variant, kind=kind), SequenceRunner())
                self.assertEqual(result["verdict"], expected)

    def test_inconsistent_change_rejection_is_inconclusive(self):
        outcomes = iter(["failed", "passed", "failed", "passed"])
        class SequenceRunner:
            def run(self, *args, **kwargs):
                return RunResult(next(outcomes), tests=1)
        result = check_variant(self.case, "suite", self.variant, SequenceRunner())
        self.assertEqual(result["verdict"], "inconclusive")