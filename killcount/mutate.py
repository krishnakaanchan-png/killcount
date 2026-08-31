"""Deterministic AST mutation engine.

Mutants are identified by a pre-order node index, which is stable for a frozen
source file. That stability is what lets us freeze a manifest once and have any
machine reproduce the exact same mutant set, byte for byte.
"""
from __future__ import annotations

import ast
import hashlib
from dataclasses import dataclass, asdict
from typing import Iterator

# --- operator tables -------------------------------------------------------

_CMP_SWAPS = {
    "Lt": ["LtE", "GtE"],
    "LtE": ["Lt", "Gt"],
    "Gt": ["GtE", "LtE"],
    "GtE": ["Gt", "Lt"],
    "Eq": ["NotEq"],
    "NotEq": ["Eq"],
    "In": ["NotIn"],
    "NotIn": ["In"],
    "Is": ["IsNot"],
    "IsNot": ["Is"],
}

_BIN_SWAPS = {
    "Add": ["Sub"],
    "Sub": ["Add"],
    "Mult": ["FloorDiv"],
    "Div": ["Mult"],
    "FloorDiv": ["Div"],
    "Mod": ["Mult"],
    "Pow": ["Mult"],
}

_BOOL_SWAPS = {"And": ["Or"], "Or": ["And"]}


def _op_name(op: ast.AST) -> str:
    return type(op).__name__


def _make_op(name: str) -> ast.AST:
    return getattr(ast, name)()


# --- specs -----------------------------------------------------------------


@dataclass(frozen=True)
class MutantSpec:
    id: str
    module: str
    node_index: int
    op: str
    variant: str
    lineno: int
    col: int
    before: str
    after: str

    def to_dict(self) -> dict:
        return asdict(self)


def _iter_nodes(node: ast.AST, counter: list[int] | None = None) -> Iterator[tuple[int, ast.AST]]:
    if counter is None:
        counter = [0]
    idx = counter[0]
    counter[0] += 1
    yield idx, node
    for child in ast.iter_child_nodes(node):
        yield from _iter_nodes(child, counter)


def _snippet(node: ast.AST) -> str:
    try:
        text = ast.unparse(node)
    except Exception:
        return type(node).__name__
    text = " ".join(text.split())
    return text if len(text) <= 90 else text[:87] + "..."


def _candidates(node: ast.AST) -> Iterator[tuple[str, str]]:
    """Yield (op, variant) mutation candidates applicable to this node."""
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            for new in _CMP_SWAPS.get(_op_name(op), []):
                yield "ROR", f"{i}:{new}"
    elif isinstance(node, ast.BinOp):
        for new in _BIN_SWAPS.get(_op_name(node.op), []):
            yield "AOR", new
    elif isinstance(node, ast.AugAssign):
        for new in _BIN_SWAPS.get(_op_name(node.op), []):
            yield "AUG", new
    elif isinstance(node, ast.BoolOp):
        for new in _BOOL_SWAPS.get(_op_name(node.op), []):
            yield "LCR", new
    elif isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, bool):
            yield "CRP", "flip"
        elif isinstance(v, int):
            yield "CRP", "zero" if v != 0 else "one"
            yield "CRP", "off_by_one"
        elif isinstance(v, float):
            yield "CRP", "zero" if v != 0 else "one"
        elif isinstance(v, str):
            yield "CRP", "empty" if v else "nonempty"
    elif isinstance(node, (ast.If, ast.While)):
        yield "NEG", "negate"
    elif isinstance(node, ast.Return) and node.value is not None:
        yield "RET", "none"
    elif isinstance(node, ast.Break):
        yield "BCR", "continue"
    elif isinstance(node, ast.Continue):
        yield "BCR", "break"
    elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        yield "SDL", "drop"


def _apply_op(node: ast.AST, op: str, variant: str) -> ast.AST:
    if op == "ROR":
        i_s, new = variant.split(":", 1)
        node.ops[int(i_s)] = _make_op(new)
    elif op in ("AOR", "AUG"):
        node.op = _make_op(variant)
    elif op == "LCR":
        node.op = _make_op(variant)
    elif op == "CRP":
        v = node.value
        if variant == "flip":
            node.value = not v
        elif variant == "zero":
            node.value = type(v)(0)
        elif variant == "one":
            node.value = type(v)(1)
        elif variant == "off_by_one":
            node.value = v + 1
        elif variant == "empty":
            node.value = ""
        elif variant == "nonempty":
            node.value = "x"
    elif op == "NEG":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
    elif op == "RET":
        node.value = ast.Constant(value=None)
    elif op == "BCR":
        return ast.Continue() if variant == "continue" else ast.Break()
    elif op == "SDL":
        return ast.Pass()
    else:
        raise ValueError(f"unknown op {op}")
    return node


class _Applier(ast.NodeTransformer):
    def __init__(self, target: int, op: str, variant: str) -> None:
        self.counter = [0]
        self.target = target
        self.op = op
        self.variant = variant
        self.hit = False

    def visit(self, node: ast.AST) -> ast.AST:
        idx = self.counter[0]
        self.counter[0] += 1
        if idx == self.target:
            self.hit = True
            return _apply_op(node, self.op, self.variant)
        return self.generic_visit(node)


# --- public API ------------------------------------------------------------


def source_hash(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]


def _docstring_nodes(tree: ast.AST) -> set[int]:
    """id()s of Constant nodes that are docstrings - mutating those is noise."""
    out: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                if isinstance(body[0].value.value, str):
                    out.add(id(body[0].value))
    return out


def generate(module: str, source: str) -> list[MutantSpec]:
    """Enumerate every mutant for a module. Deterministic given the source."""
    tree = ast.parse(source)
    skip = _docstring_nodes(tree)
    specs: list[MutantSpec] = []
    for idx, node in _iter_nodes(tree):
        if id(node) in skip:
            continue
        before = _snippet(node)
        for op, variant in _candidates(node):
            mutated = apply(source, idx, op, variant)
            if mutated is None or mutated == source:
                continue
            after_node = _find_node(ast.parse(mutated), idx)
            specs.append(
                MutantSpec(
                    id=f"{module}#{idx}#{op}#{variant}",
                    module=module,
                    node_index=idx,
                    op=op,
                    variant=variant,
                    lineno=getattr(node, "lineno", 0),
                    col=getattr(node, "col_offset", 0),
                    before=before,
                    after=_snippet(after_node) if after_node is not None else "<deleted>",
                )
            )
    return specs


def _find_node(tree: ast.AST, index: int) -> ast.AST | None:
    for idx, node in _iter_nodes(tree):
        if idx == index:
            return node
    return None


def apply(source: str, node_index: int, op: str, variant: str) -> str | None:
    """Return mutated source, or None if the mutation does not compile."""
    tree = ast.parse(source)
    applier = _Applier(node_index, op, variant)
    tree = applier.visit(tree)
    if not applier.hit:
        return None
    ast.fix_missing_locations(tree)
    try:
        mutated = ast.unparse(tree)
        compile(mutated, "<mutant>", "exec")
    except (SyntaxError, ValueError):
        return None
    return mutated


def apply_spec(source: str, spec: dict) -> str | None:
    return apply(source, spec["node_index"], spec["op"], spec["variant"])
