from __future__ import annotations

import ast
import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from killcount import mutate


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Variant:
    id: str
    kind: str
    source: str
    contract_suite: str
    requirement: str
    authority: str
    reviewer: str = ""
    review: str = "pending"
    reason: str = ""
    partition: str = "feedback"

    def __post_init__(self):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", self.id):
            raise ValueError("Variant IDs must be short filesystem-safe identifiers")
        if self.kind not in {"fix", "refactor", "bug"}:
            raise ValueError("Variant kind must be fix, refactor, or bug")
        if self.review not in {"pending", "approved", "rejected"}:
            raise ValueError("Review must be pending, approved, or rejected")
        if self.partition not in {"feedback", "holdout"}:
            raise ValueError("Invalid variant partition")
        if self.review == "approved" and not all((self.reviewer.strip(), self.reason.strip(),
                                                   self.requirement.strip(), self.authority.strip(),
                                                   self.contract_suite.strip())):
            raise ValueError("Approval requires a reviewer, reason, requirement, authority, and contract test")


@dataclass(frozen=True)
class FrozenCase:
    module: str
    source: str
    mutations: list[dict]
    variants: list[Variant] = field(default_factory=list)
    seed: str = "testguard-v1"
    source_revision: str = "working-tree"
    origin: str = "user-provided"
    minimum_detection: float = 0.8
    schema_version: int = 1

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def fingerprint(self) -> str:
        return digest(json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")))

    @classmethod
    def from_dict(cls, data: dict) -> FrozenCase:
        return cls(**{**data, "variants": [Variant(**value) for value in data.get("variants", [])]})


def freeze(module: str, source: str, *, variants: list[Variant] | None = None,
           seed: str = "testguard-v1", holdout_fraction: float = 0.25,
           max_mutants: int = 200, source_revision: str = "working-tree",
           origin: str = "user-provided", minimum_detection: float = 0.8) -> FrozenCase:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", module) or module.startswith("test_"):
        raise ValueError("Expected a bare Python module name")
    if not 0 < holdout_fraction < 1 or not 0 <= minimum_detection <= 1:
        raise ValueError("Invalid evaluation fractions")
    if not 1 <= max_mutants <= 1000 or len(source.encode()) > 250_000:
        raise ValueError("Evaluation exceeds the single-module budget")
    tree = ast.parse(source)
    if sum(1 for _ in ast.walk(tree)) > 2000:
        raise ValueError("Select a smaller module (maximum 2000 AST nodes)")
    candidates = [spec.to_dict() for spec in mutate.generate(module, source)]
    candidates.sort(key=lambda spec: digest(f"{seed}:{spec['id']}"))
    candidates = candidates[:max_mutants]
    locations = sorted({spec["lineno"] for spec in candidates}, key=lambda line: digest(f"{seed}:{module}:{line}"))
    holdout_count = min(len(locations) - 1, max(1, round(len(locations) * holdout_fraction))) if len(locations) > 1 else 0
    hidden_locations = set(locations[:holdout_count])
    mutations = [{**spec, "partition": "holdout" if spec["lineno"] in hidden_locations else "feedback"}
                 for spec in candidates]
    selected_variants = variants or []
    if len({variant.id for variant in selected_variants}) != len(selected_variants):
        raise ValueError("Variant IDs must be unique")
    return FrozenCase(module, source, mutations, selected_variants, seed, source_revision, origin, minimum_detection)


def load_project(path: Path, workspace: Path | None = None) -> tuple[FrozenCase, str]:
    path = path.resolve()
    root = (workspace or path.parent).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))

    def read(relative: str) -> str:
        selected = (path.parent / relative).resolve()
        if not selected.is_relative_to(root) or not selected.is_file():
            raise ValueError(f"Project file is outside the allowed workspace or missing: {relative}")
        if selected.stat().st_size > 250_000:
            raise ValueError("Project files must be under 250 KB")
        return selected.read_text(encoding="utf-8")

    variants = []
    for entry in data.get("variants", []):
        values = dict(entry)
        values["source"] = read(values.pop("source_path"))
        values["contract_suite"] = read(values.pop("contract_test_path"))
        variants.append(Variant(**values))
    case = freeze(data["module"], read(data["source_path"]), variants=variants,
                  seed=data.get("seed", "testguard-v1"), max_mutants=data.get("max_mutants", 200),
                  holdout_fraction=data.get("holdout_fraction", 0.25),
                  source_revision=data.get("source_revision", "working-tree"),
                  origin=data.get("origin", "user-provided"),
                  minimum_detection=data.get("minimum_detection", 0.8))
    return case, read(data["suite_path"]) if data.get("suite_path") else ""