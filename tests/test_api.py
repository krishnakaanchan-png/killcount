import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from testguard.api import _add_evaluators, create_app
from testguard.cases import freeze
from testguard.runner import RunResult
from testguard.store import Store


class PassingRunner:
    identity = {"isolated": True, "mode": "fake"}

    def run(self, *args, **kwargs):
        return RunResult("passed", tests=1)


class APITests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.store = Store(self.temporary.name, PassingRunner())
        self.client = TestClient(create_app(self.store), base_url="http://localhost")
        self.addCleanup(self.client.close)
        self.token = self.client.get("/api/session").json()["csrf_token"]

    def test_cross_origin_writes_are_rejected(self):
        response = self.client.post("/api/runs", json={}, headers={"origin": "https://untrusted.example", "x-testguard-token": self.token})
        self.assertEqual(response.status_code, 403)

    def test_writes_require_local_session_token(self):
        self.assertEqual(self.client.post("/api/runs", json={}).status_code, 403)

    def test_unknown_hosts_are_rejected(self):
        self.assertEqual(self.client.get("/api/runs", headers={"host": "attacker.example"}).status_code, 400)

    def test_create_submit_finalize_and_review(self):
        response = self.client.post("/api/runs", json={"module": "sample", "source": "def inc(value):\n    return value + 1\n"},
                                    headers={"x-testguard-token": self.token})
        self.assertEqual(response.status_code, 201)
        run_id = response.json()["id"]
        report = self.client.post(f"/api/runs/{run_id}/finalize", json={"source": "suite"},
                                 headers={"x-testguard-token": self.token})
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.json()["phase"], "final")
        self.assertIn("suite_hash", self.client.get(f"/api/runs/{run_id}").json()["report"])

    def test_foundry_binds_evidence_to_exact_input(self):
        case = freeze("sample", "def inc(value):\n    if value < 0:\n        return 0\n    return value + 1\n")
        run_id = self.store.start(case)["id"]
        report = self.store.finalize(run_id, "suite")
        app = FastAPI()
        _add_evaluators(app, self.store)
        with TestClient(app) as client, patch.dict(os.environ, {"TESTGUARD_EVALUATOR_TOKEN": "x" * 32}):
            payload = {"data": {"item": {"run_id": run_id, "suite_hash": report["suite_hash"], "case_hash": report["case_hash"]}}}
            self.assertEqual(client.post("/evaluators/fault_detection", json=payload).status_code, 401)
            response = client.post("/evaluators/fault_detection", json=payload, headers={"authorization": "Bearer " + "x" * 32})
            self.assertEqual(response.status_code, 200)
            payload["data"]["item"]["suite_hash"] = "wrong"
            self.assertEqual(client.post("/evaluators/fault_detection", json=payload, headers={"authorization": "Bearer " + "x" * 32}).status_code, 400)

    def test_csp_restricts_script_and_frames(self):
        response = self.client.get("/api/runs")
        self.assertIn("script-src 'self'", response.headers["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])

    def test_entra_authentication_requires_correct_role_and_audience(self):
        tenant = "00000000-0000-0000-0000-000000000001"
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        app = FastAPI()
        _add_evaluators(app, self.store)
        claims = {"iss": f"https://login.microsoftonline.com/{tenant}/v2.0", "aud": "testguard-api",
                  "exp": int(time.time()) + 300, "roles": ["TestGuard.Evaluate"]}
        environment = {"TESTGUARD_ENTRA_TENANT_ID": tenant, "TESTGUARD_ENTRA_AUDIENCE": "testguard-api"}
        with patch.dict(os.environ, environment, clear=True), patch("testguard.api.jwt.PyJWKClient") as keys, TestClient(app) as client:
            keys.return_value.get_signing_key_from_jwt.return_value = SimpleNamespace(key=private.public_key())
            for override, expected in (({}, 400), ({"roles": []}, 403), ({"aud": "wrong"}, 401), ({"exp": 1}, 401)):
                token = jwt.encode({**claims, **override}, private, algorithm="RS256")
                response = client.post("/evaluators/policy", json={"data": {"item": {"run_id": "invalid"}}},
                                       headers={"authorization": f"Bearer {token}"})
                self.assertEqual(response.status_code, expected)