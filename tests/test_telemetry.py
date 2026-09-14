import os
import unittest
from unittest.mock import patch

from testguard.telemetry import emit_summary, summary_attributes


class TelemetryTests(unittest.TestCase):
    def test_telemetry_is_off_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(emit_summary({}), "disabled")

    def test_export_attributes_exclude_code_prompts_and_identities(self):
        report = {"run_id": "run", "decision": "blocked", "valid": True, "runner": {"isolated": True},
                  "faults": {}, "source": "SECRET_SOURCE", "suite": "SECRET_SUITE", "reviewer": "PRIVATE_NAME",
                  "variants": [{"requirement": "PRIVATE_REQUIREMENT"}], "origin": "PRIVATE_ORIGIN"}
        attributes = summary_attributes(report)
        self.assertEqual(set(attributes), {"testguard.run_id", "testguard.decision", "testguard.valid", "testguard.isolated"})
        self.assertNotIn("PRIVATE", str(attributes))