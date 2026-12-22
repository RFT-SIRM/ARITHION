"""Independent Fraction-based verifier for conditional proof-object v2.

This module intentionally imports neither the primary v0.2 kernel nor its
proof-object codec. It parses the wire format independently and uses
fractions.Fraction as its rational semantics.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import hmac
import json
import re
from typing import Any

FORMAT = "arithion-proof-object"
VERSION = 2
KERNEL = "arithion-q-equality/0.2"
MAX_BYTES = 2 * 1024 * 1024
MAX_INTEGER_DIGITS = 4096
MAX_DEPTH = 96
MAX_NODES = 20_000
MAX_VARIABLES = 4_096
_INTEGER = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}\Z")
_DECIMAL_CHUNK_BASE = 10 ** 9
_MAX_INTEGER_ABS = 10 ** MAX_INTEGER_DIGITS


class IndependentVerificationError(ValueError):
    """The independent verifier rejected a malformed or invalid v2 proof."""


@dataclass(frozen=True)
class IndependentResultV2:
    variables: tuple[str, ...]
    assumptions: tuple[tuple[tuple, tuple], ...]
    left: tuple
    right: tuple
    kernel: str
    digest_sha256: str

    @property
    def is_conditional(self) -> bool:
        return bool(self.assumptions)


@dataclass
class _Budget:
    nodes: int = 0

    def visit(self, depth: int, where: str) -> None:
        if depth > MAX_DEPTH:
            raise IndependentVerificationError(f"{where}: depth limit exceeded")
        self.nodes += 1
        if self.nodes > MAX_NODES:
            raise IndependentVerificationError("combined node budget exceeded")


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise IndependentVerificationError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def _no_float(_: str) -> None:
    raise IndependentVerificationError("floating-point JSON values are forbidden")


def _no_constant(value: str) -> None:
    raise IndependentVerificationError(f"non-standard JSON constant is forbidden: {value}")


def _parse_json_integer(value: str) -> int:
    # Version and all indices are small bounded JSON integers.
    if len(value.lstrip("-")) > 16:
        raise IndependentVerificationError("JSON integer token is too large")
    return int(value)


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(
            value, ensure_ascii=False, allow_nan=False,
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise IndependentVerificationError("document cannot be canonically encoded") from exc


def _object(value: Any, fields: set[str], where: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != fields:
        raise IndependentVerificationError(f"{where}: field set mismatch")
    return value


def _tagged(value: Any, tag: str, fields: set[str]) -> dict[str, Any]:
    obj = _object(value, fields | {"tag"}, tag)
    if obj["tag"] != tag:
        raise IndependentVerificationError(f"expected {tag} node")
    return obj


def _parse_decimal_integer(value: str) -> int:
    """Parse bounded canonical decimal text without CPython's global digit cap."""
    negative = value.startswith("-")
    digits = value[1:] if negative else value
    first_width = len(digits) % 9 or 9
    result = int(digits[:first_width])
    for offset in range(first_width, len(digits), 9):
        result = result * _DECIMAL_CHUNK_BASE + int(digits[offset:offset + 9])
    return -result if negative else result


def _rational(value: Any) -> Fraction:
    obj = _tagged(value, "q", {"numerator", "denominator"})
    numerator_text, denominator_text = obj["numerator"], obj["denominator"]
    if not isinstance(numerator_text, str) or not isinstance(denominator_text, str):
        raise IndependentVerificationError("rational components must be strings")
    if _INTEGER.fullmatch(numerator_text) is None or _INTEGER.fullmatch(denominator_text) is None:
        raise IndependentVerificationError("rational components must be canonical decimal integers")
    if len(numerator_text.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise IndependentVerificationError("numerator digit limit exceeded")
    if len(denominator_text) > MAX_INTEGER_DIGITS:
        raise IndependentVerificationError("denominator digit limit exceeded")
    numerator = _parse_decimal_integer(numerator_text)
    denominator = _parse_decimal_integer(denominator_text)
    if denominator <= 0:
        raise IndependentVerificationError("denominator must be positive")
    result = Fraction(numerator, denominator)
    if result.numerator != numerator or result.denominator != denominator:
        raise IndependentVerificationError("rational is not reduced and canonical")
    return result


def _bounded_fraction(value: Fraction) -> Fraction:
    if abs(value.numerator) >= _MAX_INTEGER_ABS:
        raise IndependentVerificationError("computed numerator digit limit exceeded")
    if value.denominator >= _MAX_INTEGER_ABS:
        raise IndependentVerificationError("computed denominator digit limit exceeded")
    return value


def _variables(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise IndependentVerificationError("context.variables must be an array")
    if len(value) > MAX_VARIABLES:
        raise IndependentVerificationError("variable table limit exceeded")
    result: list[str] = []
    previous = None
    for name in value:
        if not isinstance(name, str) or _VARIABLE.fullmatch(name) is None:
            raise IndependentVerificationError("variable name is not a bounded ASCII identifier")
        if previous is not None and name <= previous:
            raise IndependentVerificationError("variable names are not unique and sorted")
        result.append(name)
        previous = name
    return tuple(result)


def _expression(
    node: Any,
    variable_count: int,
    budget: _Budget,
    depth: int = 0,
) -> tuple[tuple, Fraction | None]:
    budget.visit(depth, "expression")
    if not isinstance(node, dict) or not isinstance(node.get("tag"), str):
        raise IndependentVerificationError("expression node must be tagged")
    tag = node["tag"]
    if tag == "q-const":
        obj = _tagged(node, tag, {"value"})
        value = _rational(obj["value"])
        return ("q", value.numerator, value.denominator), value
    if tag == "q-var":
        obj = _tagged(node, tag, {"index"})
        index = obj["index"]
        if type(index) is not int or index < 0 or index >= variable_count:
            raise IndependentVerificationError("variable index is invalid or outside the table")
        return ("var", index), None
    if tag in ("q-add", "q-mul"):
        obj = _tagged(node, tag, {"left", "right"})
        left_ast, left_value = _expression(obj["left"], variable_count, budget, depth + 1)
        right_ast, right_value = _expression(obj["right"], variable_count, budget, depth + 1)
        constructor = "add" if tag == "q-add" else "mul"
        if left_value is None or right_value is None:
            return (constructor, left_ast, right_ast), None
        if tag == "q-add":
            result = _bounded_fraction(left_value + right_value)
        else:
            result = _bounded_fraction(left_value * right_value)
        return (constructor, left_ast, right_ast), result
    if tag == "q-neg":
        obj = _tagged(node, tag, {"value"})
        child_ast, child_value = _expression(obj["value"], variable_count, budget, depth + 1)
        result = None if child_value is None else _bounded_fraction(-child_value)
        return ("neg", child_ast), result
    raise IndependentVerificationError(f"unknown expression tag: {tag}")


def _equality(
    value: Any,
    variable_count: int,
    budget: _Budget,
) -> tuple[tuple, tuple]:
    obj = _tagged(value, "q-equality", {"left", "right"})
    left, _ = _expression(obj["left"], variable_count, budget)
    right, _ = _expression(obj["right"], variable_count, budget)
    return left, right


def _proof(
    node: Any,
    assumptions: tuple[tuple[tuple, tuple], ...],
    variable_count: int,
    budget: _Budget,
    depth: int = 0,
) -> tuple[tuple, tuple]:
    budget.visit(depth, "proof")
    if not isinstance(node, dict) or not isinstance(node.get("tag"), str):
        raise IndependentVerificationError("proof node must be tagged")
    tag = node["tag"]
    if tag == "refl":
        obj = _tagged(node, tag, {"expression"})
        ast, _ = _expression(obj["expression"], variable_count, budget, depth + 1)
        return ast, ast
    if tag == "assume":
        obj = _tagged(node, tag, {"index"})
        index = obj["index"]
        if type(index) is not int or index < 0 or index >= len(assumptions):
            raise IndependentVerificationError("assumption index is invalid or outside the context")
        return assumptions[index]
    if tag == "symm":
        obj = _tagged(node, tag, {"proof"})
        left, right = _proof(obj["proof"], assumptions, variable_count, budget, depth + 1)
        return right, left
    if tag == "trans":
        obj = _tagged(node, tag, {"first", "second"})
        left, middle = _proof(obj["first"], assumptions, variable_count, budget, depth + 1)
        middle2, right = _proof(obj["second"], assumptions, variable_count, budget, depth + 1)
        if middle != middle2:
            raise IndependentVerificationError("transitivity middle expressions differ")
        return left, right
    if tag in ("congr-add", "congr-mul"):
        obj = _tagged(node, tag, {"left", "right"})
        left_a, left_b = _proof(obj["left"], assumptions, variable_count, budget, depth + 1)
        right_a, right_b = _proof(obj["right"], assumptions, variable_count, budget, depth + 1)
        constructor = "add" if tag == "congr-add" else "mul"
        return (constructor, left_a, right_a), (constructor, left_b, right_b)
    if tag == "congr-neg":
        obj = _tagged(node, tag, {"proof"})
        left, right = _proof(obj["proof"], assumptions, variable_count, budget, depth + 1)
        return ("neg", left), ("neg", right)
    if tag == "normalize":
        obj = _tagged(node, tag, {"left", "right", "normal_form"})
        left_ast, left_value = _expression(obj["left"], variable_count, budget, depth + 1)
        right_ast, right_value = _expression(obj["right"], variable_count, budget, depth + 1)
        claimed = _rational(obj["normal_form"])
        if left_value is None or right_value is None:
            raise IndependentVerificationError("normalize accepts closed expressions only")
        if left_value != right_value or left_value != claimed:
            raise IndependentVerificationError("normalization certificate is false")
        return left_ast, right_ast
    raise IndependentVerificationError(f"unknown proof rule: {tag}")


def verify_proof_bytes(data: bytes | str) -> IndependentResultV2:
    """Verify conditional proof-object v2 without calling the primary checker."""
    if isinstance(data, str):
        try:
            raw = data.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise IndependentVerificationError("input is not valid UTF-8 text") from exc
    elif isinstance(data, bytes):
        raw = data
    else:
        raise IndependentVerificationError("input must be bytes or str")
    if len(raw) > MAX_BYTES:
        raise IndependentVerificationError("document byte limit exceeded")
    try:
        document = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_pairs,
            parse_float=_no_float,
            parse_constant=_no_constant,
            parse_int=_parse_json_integer,
        )
    except IndependentVerificationError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise IndependentVerificationError("invalid proof-object JSON") from exc
    if not isinstance(document, dict) or _canonical(document) != raw:
        raise IndependentVerificationError("document is not canonical UTF-8 JSON")
    obj = _object(
        document,
        {"format", "version", "kernel", "context", "statement", "proof", "sha256"},
        "envelope",
    )
    if obj["format"] != FORMAT or type(obj["version"]) is not int or obj["version"] != VERSION:
        raise IndependentVerificationError("unsupported proof-object format or version")
    if obj["kernel"] != KERNEL:
        raise IndependentVerificationError("unsupported proof kernel")
    digest = obj["sha256"]
    if not isinstance(digest, str) or _DIGEST.fullmatch(digest) is None:
        raise IndependentVerificationError("invalid SHA-256 field")
    body = {key: value for key, value in obj.items() if key != "sha256"}
    expected = hashlib.sha256(_canonical(body)).hexdigest()
    if not hmac.compare_digest(digest, expected):
        raise IndependentVerificationError("SHA-256 mismatch")

    context_obj = _object(obj["context"], {"variables", "assumptions"}, "context")
    variables = _variables(context_obj["variables"])
    if not isinstance(context_obj["assumptions"], list):
        raise IndependentVerificationError("context.assumptions must be an array")
    budget = _Budget()
    assumptions = tuple(
        _equality(item, len(variables), budget)
        for item in context_obj["assumptions"]
    )
    statement = _tagged(obj["statement"], "q-equality", {"left", "right"})
    left_ast, _ = _expression(statement["left"], len(variables), budget)
    right_ast, _ = _expression(statement["right"], len(variables), budget)
    proof_left, proof_right = _proof(
        obj["proof"], assumptions, len(variables), budget
    )
    if (proof_left, proof_right) != (left_ast, right_ast):
        raise IndependentVerificationError("proof judgment differs from declared statement")
    return IndependentResultV2(
        variables, assumptions, left_ast, right_ast, KERNEL, digest
    )


__all__ = [
    "IndependentVerificationError", "IndependentResultV2", "verify_proof_bytes",
]
