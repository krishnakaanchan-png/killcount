import copy
import os
import tempfile
import unittest
from unittest.mock import patch

from testguard.cases import freeze
from testguard.cloud import _account_url, evidence_bundle, validate_bundle
from testguard.runner import RunResult
from testguard.store import Store


class RunnerStub:
    identity = {"isolated": True}

    def run(self, *args, **kwargs):
        return RunResult("passed", tests=1)


class CloudEvidenceTests(unittest.TestCase):
    def test_published_bundle_is_bound_to_source_suite_and_report(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory, RunnerStub())
            case = freeze("sample", "def inc(value):\n    return value + 1\n", max_mutants=4)
            run_id = store.start(case)["id"]
            report = store.finalize(run_id, "suite")
            bundle = evidence_bundle(store, run_id)
            self.assertEqual(validate_bundle(bundle), report)
            tampered = copy.deepcopy(bundle)
            tampered["report"]["decision"] = "meets_policy"
            with self.assertRaisesRegex(ValueError, "integrity"):
                validate_bundle(tampered)

    def test_storage_endpoints_cannot_forward_credentials_elsewhere(self):
        for url in ("http://demo.blob.core.windows.net", "https://external.example", "https://demo.blob.core.windows.net/?sig=secret"):
            with patch.dict(os.environ, {"TESTGUARD_STORAGE_ACCOUNT_URL": url}):
                with self.assertRaises(ValueError):
                    _account_url()