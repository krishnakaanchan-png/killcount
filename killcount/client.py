"""Endpoint-agnostic Claude client with capability probing.

The evaluation must run against the first-party Anthropic API *and* against
OpenAI-style routers that proxy Claude, because a judge reproducing this will
use their own credentials and their own endpoint. Routers frequently reject
newer Anthropic-only request parameters, so rather than assume, we probe once
and record what the endpoint actually accepts. The probe result is written into
the run directory as part of the reproducibility evidence.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path

import anthropic

def _load_dotenv() -> None:
    """Read .env into the environment without adding a dependency.

    Existing environment variables always win, so a shell export overrides the
    file rather than the other way round.
    """
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

DEFAULT_MODEL = os.environ.get("KILLCOUNT_MODEL") or "claude-opus-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"


@dataclass
class Capabilities:
    model: str
    base_url: str
    basic: bool = False
    thinking: bool = False
    effort: bool = False
    tools: bool = False
    strict_tools: bool = False
    fallbacks: bool = False
    notes: list[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def make_client() -> anthropic.Anthropic:
    """Build a client from the environment.

    KILLCOUNT_BASE_URL wins over ANTHROPIC_BASE_URL, so a router can be used
    without disturbing anything else on the machine.
    """
    base_url = os.environ.get("KILLCOUNT_BASE_URL") or os.environ.get("ANTHROPIC_BASE_URL")
    api_key = os.environ.get("KILLCOUNT_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
    kwargs = {}
    if base_url:
        kwargs["base_url"] = base_url
    if api_key:
        kwargs["api_key"] = api_key
    return anthropic.Anthropic(**kwargs)


PING = [{"role": "user", "content": "Reply with the single word: ok"}]

_PROBE_TOOL = {
    "name": "echo",
    "description": "Echo a word back.",
    "input_schema": {
        "type": "object",
        "properties": {"word": {"type": "string"}},
        "required": ["word"],
        "additionalProperties": False,
    },
}


def probe(model: str = DEFAULT_MODEL, verbose: bool = True) -> Capabilities:
    client = make_client()
    caps = Capabilities(model=model, base_url=str(client.base_url), notes=[])

    def attempt(label: str, **kwargs) -> bool:
        try:
            client.messages.create(model=model, max_tokens=64, messages=PING, **kwargs)
            return True
        except Exception as exc:
            caps.notes.append(f"{label}: {type(exc).__name__}: {str(exc)[:200]}")
            return False

    caps.basic = attempt("basic")
    if not caps.basic:
        if verbose:
            _print(caps)
        return caps

    caps.thinking = attempt("thinking", thinking={"type": "adaptive"})
    caps.effort = attempt("effort", output_config={"effort": "high"})
    caps.tools = attempt("tools", tools=[_PROBE_TOOL])
    caps.strict_tools = attempt("strict_tools", tools=[{**_PROBE_TOOL, "strict": True}])

    try:
        client.beta.messages.create(
            model=model, max_tokens=64, messages=PING,
            betas=[FALLBACK_BETA], fallbacks="default",
        )
        caps.fallbacks = True
    except Exception as exc:
        caps.notes.append(f"fallbacks: {type(exc).__name__}: {str(exc)[:200]}")

    if verbose:
        _print(caps)
    return caps


def _print(caps: Capabilities) -> None:
    print(f"endpoint : {caps.base_url}")
    print(f"model    : {caps.model}")
    for field in ("basic", "thinking", "effort", "tools", "strict_tools", "fallbacks"):
        print(f"  {field:<13} {'yes' if getattr(caps, field) else 'NO'}")
    for note in caps.notes or []:
        print(f"  ! {note}")


def request_kwargs(caps: Capabilities) -> dict:
    """Only the optional parameters this endpoint actually accepts."""
    kwargs: dict = {}
    if caps.thinking:
        kwargs["thinking"] = {"type": "adaptive"}
    if caps.effort:
        kwargs["output_config"] = {"effort": "high"}
    return kwargs


CACHE = Path(__file__).resolve().parent.parent / "eval" / "capabilities.json"


def load_or_probe(model: str = DEFAULT_MODEL, refresh: bool = False) -> Capabilities:
    if CACHE.exists() and not refresh:
        data = json.loads(CACHE.read_text())
        if data.get("model") == model:
            return Capabilities(**data)
    caps = probe(model)
    if caps.basic:
        # never cache a failed probe - the next run would inherit the failure
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(caps.to_dict(), indent=1))
    return caps


if __name__ == "__main__":
    import sys
    load_or_probe(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL, refresh=True)
