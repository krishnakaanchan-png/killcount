"""Trajectory recording.

Every model turn, every tool call, and every tool response is appended to a
JSONL file as it happens. The submission's agent-trajectory deliverable is
these files, unedited.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


def _plain(obj: Any) -> Any:
    """Best-effort conversion of SDK objects into JSON-serialisable data."""
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, list):
        return [_plain(o) for o in obj]
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    return obj


class Trajectory:
    def __init__(self, path: Path, meta: dict) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("")
        self.started = time.time()
        self.input_tokens = 0
        self.output_tokens = 0
        self.cache_read_tokens = 0
        self.record("meta", meta)

    def record(self, kind: str, payload: Any) -> None:
        row = {"t": round(time.time() - self.started, 3), "type": kind, "data": _plain(payload)}
        with self.path.open("a") as fh:
            fh.write(json.dumps(row, default=str) + "\n")

    def note_usage(self, usage: Any) -> None:
        self.input_tokens += getattr(usage, "input_tokens", 0) or 0
        self.output_tokens += getattr(usage, "output_tokens", 0) or 0
        self.cache_read_tokens += getattr(usage, "cache_read_input_tokens", 0) or 0

    def cost_usd(self, in_rate: float = 5.0, out_rate: float = 25.0) -> float:
        """Claude Opus 5 list pricing, USD per million tokens."""
        return (self.input_tokens * in_rate + self.output_tokens * out_rate) / 1_000_000

    def summary(self) -> dict:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "cost_usd": round(self.cost_usd(), 4),
            "wall_seconds": round(time.time() - self.started, 1),
        }
