import json
import tempfile
import unittest
from pathlib import Path

from testguard.cases import freeze, load_project
from testguard.contracts import approve, save_proposal
from testguard.runner import RunResult


class ContractRunner:
    def run(self, module, source, suite):
        return RunResult("passed" if "return 2" in source else "failed", tests=1)


class ContractProposalTests(unittest.TestCase):
    def test_executed_model_proposal_is_still_pending(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "proposal"
            case = freeze("sample", "def pages():\n    return 3\n")
            data = {"id": "pages", "kind": "fix", "source": "def pages():\n    return 2\n",
                    "contract_suite": "import sample\ndef test_pages(): assert sample.pages() == 2",
                    "requirement": "Two pages", "reason": "Explicit requirement"}
            result = save_proposal(case, data, "Two pages", "requirements.md", destination, ContractRunner())
            self.assertTrue(result["execution_matches_proposal"])
            self.assertEqual(result["review"], "pending")
            loaded, _ = load_project(destination / "project.json")
            self.assertEqual(loaded.variants[0].review, "pending")
            output = destination / "approved.json"
            approve(destination / "project.json", "pages", "reviewer", "Confirmed against accepted requirement", output)
            approved, _ = load_project(output)
            self.assertEqual(approved.variants[0].review, "approved")
            self.assertEqual(json.loads((destination / "project.json").read_text())["variants"][0]["review"], "pending")

    def test_proposal_cannot_self_approve(self):
        case = freeze("sample", "value = 1")
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                save_proposal(case, {"id": "example", "kind": "fix", "source": "value = 2", "contract_suite": "",
                                     "requirement": "Example", "reason": "Example", "review": "approved"},
                              "Example", "requirements", Path(directory) / "proposal", ContractRunner())