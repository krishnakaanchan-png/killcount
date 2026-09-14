from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from dotenv import load_dotenv
from openai import OpenAI


@dataclass(frozen=True)
class AzureConfig:
    endpoint: str
    deployment: str
    reasoning_effort: str | None = None

    def __post_init__(self):
        parsed = urlsplit(self.endpoint)
        suffixes = (".openai.azure.com", ".services.ai.azure.com", ".openai.azure.us", ".openai.azure.cn")
        if (parsed.scheme != "https" or not (parsed.hostname or "").endswith(suffixes)
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.port not in (None, 443) or parsed.path.rstrip("/") not in ("", "/openai/v1")):
            raise ValueError("Configure a Microsoft Azure HTTPS resource endpoint, not a third-party API")
        if not self.deployment.strip():
            raise ValueError("AZURE_OPENAI_DEPLOYMENT must name your deployed model")
        if self.reasoning_effort not in (None, "low", "medium", "high"):
            raise ValueError("Reasoning effort must be low, medium, or high when configured")

    @property
    def base_url(self) -> str:
        return self.endpoint.rstrip("/").removesuffix("/openai/v1") + "/openai/v1/"

    @classmethod
    def from_env(cls) -> AzureConfig:
        load_dotenv(Path.cwd() / ".env", override=False)
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "")
        deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "")
        if not endpoint or not deployment:
            raise ValueError("Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT; authenticate with az login or managed identity")
        return cls(endpoint, deployment, os.getenv("TESTGUARD_REASONING_EFFORT") or None)


class AzureModel:
    def __init__(self, config: AzureConfig | None = None, *, client=None):
        self.config = config or AzureConfig.from_env()
        self.credential = None
        if client is not None:
            self.client = client
        else:
            key = os.getenv("AZURE_OPENAI_API_KEY")
            if not key:
                self.credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
                key = get_bearer_token_provider(self.credential, "https://ai.azure.com/.default")
            self.client = OpenAI(base_url=self.config.base_url, api_key=key, timeout=90, max_retries=2)

    def complete(self, messages: list[dict], *, tools: list[dict] | None = None, max_tokens: int = 8000):
        arguments = {"model": self.config.deployment, "messages": messages,
                     "max_completion_tokens": max_tokens, "store": False}
        if tools:
            arguments.update({"tools": tools, "parallel_tool_calls": False})
        if self.config.reasoning_effort:
            arguments["reasoning_effort"] = self.config.reasoning_effort
        return self.client.chat.completions.create(**arguments)

    def close(self):
        self.client.close()
        if self.credential:
            self.credential.close()


def usage_summary(responses: list) -> dict:
    prompt_tokens = sum(response.usage.prompt_tokens for response in responses if response.usage)
    completion_tokens = sum(response.usage.completion_tokens for response in responses if response.usage)
    cached_tokens = sum(getattr(response.usage.prompt_tokens_details, "cached_tokens", 0) or 0
                        for response in responses if response.usage and response.usage.prompt_tokens_details)
    rates = [os.getenv(key) for key in ("TESTGUARD_INPUT_USD_PER_MILLION", "TESTGUARD_OUTPUT_USD_PER_MILLION",
                                       "TESTGUARD_CACHED_INPUT_USD_PER_MILLION")]
    cost = None
    if rates[0] is not None and rates[1] is not None and (not cached_tokens or rates[2] is not None):
        parsed = [float(value or 0) for value in rates]
        if any(rate < 0 for rate in parsed):
            raise ValueError("Token prices cannot be negative")
        cost = ((prompt_tokens - cached_tokens) * parsed[0] + completion_tokens * parsed[1]
                + cached_tokens * parsed[2]) / 1_000_000
    return {"provider": "Microsoft Azure OpenAI", "input_tokens": prompt_tokens,
            "output_tokens": completion_tokens, "cached_input_tokens": cached_tokens,
            "estimated_cost_usd": round(cost, 6) if cost is not None else None,
            "cost_basis": "configured token rates" if cost is not None else "not configured"}