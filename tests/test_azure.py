import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from testguard.azure import AzureConfig, AzureModel, usage_summary


class AzureTests(unittest.TestCase):
    def test_only_microsoft_https_endpoints_are_accepted(self):
        for endpoint in ("https://api.openai.com", "http://demo.openai.azure.com", "https://demo.openai.azure.com.evil.test",
                         "https://secret@demo.openai.azure.com", "https://demo.openai.azure.com/?key=secret"):
            with self.assertRaises(ValueError):
                AzureConfig(endpoint, "deployment")

    def test_v1_endpoint_is_normalized(self):
        for endpoint in ("https://demo.openai.azure.com", "https://demo.openai.azure.com/openai/v1/"):
            self.assertEqual(AzureConfig(endpoint, "deployment").base_url, "https://demo.openai.azure.com/openai/v1/")

    def test_azure_deployment_is_passed_to_sdk(self):
        sdk = Mock()
        model = AzureModel(AzureConfig("https://demo.openai.azure.com", "approved-deployment"), client=sdk)
        model.complete([{"role": "user", "content": "hello"}], tools=[{"type": "function"}])
        arguments = sdk.chat.completions.create.call_args.kwargs
        self.assertEqual(arguments["model"], "approved-deployment")
        self.assertFalse(arguments["store"])
        self.assertFalse(arguments["parallel_tool_calls"])
        self.assertNotIn("reasoning_effort", arguments)

    def test_no_azure_configuration_fails_without_third_party_fallback(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "not-a-real-key"}, clear=True), patch("testguard.azure.load_dotenv"):
            with self.assertRaisesRegex(ValueError, "AZURE_OPENAI_ENDPOINT"):
                AzureConfig.from_env()

    def test_cost_is_unknown_without_configured_prices(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(usage_summary([])["estimated_cost_usd"])

    def test_cached_tokens_use_explicit_cache_price(self):
        response = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20,
                                                          prompt_tokens_details=SimpleNamespace(cached_tokens=40)))
        rates = {"TESTGUARD_INPUT_USD_PER_MILLION": "10", "TESTGUARD_OUTPUT_USD_PER_MILLION": "20",
                 "TESTGUARD_CACHED_INPUT_USD_PER_MILLION": "1"}
        with patch.dict(os.environ, rates, clear=True):
            self.assertAlmostEqual(usage_summary([response])["estimated_cost_usd"], 0.00104)