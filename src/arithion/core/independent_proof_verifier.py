"""Independent verifier for the closed-Q proof-object v1 format.

This module deliberately imports neither the primary proof kernel nor its
proof-object codec. It uses Python's Fraction as a separate arithmetic oracle.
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
VERSION = 1
KERNEL = "arithion-q-equality/0.1"
MAX_BYTES = 2 * 1024 * 1024
MAX_INTEGER_DIGITS = 4096
MAX_DEPTH = 96
MAX_NODES = 20_000
_INTEGER = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_DECIMAL_CHUNK_BASE = 10 ** 9


class IndependentVerificationError(ValueError):
    """The independent verifier rejected a malformed or invalid certificate."""


@dataclass(frozen=True)
class IndependentResult:
    left: tuple
    right: tuple
    kernel: str
    digest_sha256: str


@dataclass
class _Budget:
    nodes: int = 0

    def visit(self, depth: int, where: str) -> None:
        if depth > MAX_DEPTH:
            raise IndependentVerificationError(f"{where}: depth limit exceeded")
        self.nodes += 1
        if self.nodes > MAX_NODES:
            raise IndependentVerificationError("node budget exceeded")


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise IndependentVerificationError(f"duplicate key: {key}")
        result[key] = value
    return result


def _no_float(_: str):
    raise IndependentVerificationError("floating-point JSON values are forbidden")


def _no_constant(value: str):
    raise IndependentVerificationError(f"non-standard JSON constant: {value}")


def _parse_int(value: str) -> int:
    # The only JSON integer in v1 is the small format version.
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
        raise IndependentVerificationError("document cannot be canonicalized") from exc


def _object(value: Any, fields: set[str], where: str) -> dict:
    if not isinstance(value, dict) or set(value) != fields:
        raise IndependentVerificationError(f"{where}: field set mismatch")
    return value


def _tagged(value: Any, tag: str, fields: set[str]) -> dict:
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
    n_text, d_text = obj["numerator"], obj["denominator"]
    if not isinstance(n_text, str) or not isinstance(d_text, str):
        raise IndependentVerificationError("rational components must be strings")
    if _INTEGER.fullmatch(n_text) is None or _INTEGER.fullmatch(d_text) is None:
        raise IndependentVerificationError("noncanonical rational integer")
    if len(n_text.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise IndependentVerificationError("numerator digit limit exceeded")
    if len(d_text) > MAX_INTEGER_DIGITS:
        raise IndependentVerificationError("denominator digit limit exceeded")
    n, d = _parse_decimal_integer(n_text), _parse_decimal_integer(d_text)
    if d <= 0:
        raise IndependentVerificationError("denominator must be positive")
    result = Fraction(n, d)
    if result.numerator != n or result.denominator != d:
        raise IndependentVerificationError("rational is not reduced")
    return result


_MAX_INTEGER_ABS = 10 ** MAX_INTEGER_DIGITS


def _bounded_fraction(value: Fraction) -> Fraction:
    # Use arithmetic bounds instead of integer-to-decimal conversion: Python
    # may impose a separate process-wide limit on int-to-string conversions.
    if abs(value.numerator) >= _MAX_INTEGER_ABS:
        raise IndependentVerificationError("computed numerator digit limit exceeded")
    if value.denominator >= _MAX_INTEGER_ABS:
        raise IndependentVerificationError("computed denominator digit limit exceeded")
    return value


def _expression(node: Any, budget: _Budget, depth: int = 0) -> tuple[tuple, Fraction]:
    budget.visit(depth, "expression")
    if not isinstance(node, dict) or not isinstance(node.get("tag"), str):
        raise IndependentVerificationError("expression node must be tagged")
    tag = node["tag"]
    if tag == "q-const":
        obj = _tagged(node, tag, {"value"})
        value = _rational(obj["value"])
        return ("q", value.numerator, value.denominator), value
    if tag in ("q-add", "q-mul"):
        obj = _tagged(node, tag, {"left", "right"})
        left_ast, left_value = _expression(obj["left"], budget, depth + 1)
        right_ast, right_value = _expression(obj["right"], budget, depth + 1)
        if tag == "q-add":
            return ("add", left_ast, right_ast), _bounded_fraction(left_value + right_value)
        return ("mul", left_ast, right_ast), _bounded_fraction(left_value * right_value)
    if tag == "q-neg":
        obj = _tagged(node, tag, {"value"})
        child_ast, child_value = _expression(obj["value"], budget, depth + 1)
        return ("neg", child_ast), _bounded_fraction(-child_value)
    raise IndependentVerificationError(f"unknown expression tag: {tag}")


def _proof(node: Any, budget: _Budget, depth: int = 0) -> tuple[tuple, tuple]:
    budget.visit(depth, "proof")
    if not isinstance(node, dict) or not isinstance(node.get("tag"), str):
        raise IndependentVerificationError("proof node must be tagged")
    tag = node["tag"]
    if tag == "refl":
        obj = _tagged(node, tag, {"expression"})
        ast, _ = _expression(obj["expression"], budget, depth + 1)
        return ast, ast
    if tag == "symm":
        obj = _tagged(node, tag, {"proof"})
        left, right = _proof(obj["proof"], budget, depth + 1)
        return right, left
    if tag == "trans":
        obj = _tagged(node, tag, {"first", "second"})
        a, b = _proof(obj["first"], budget, depth + 1)
        c, d = _proof(obj["second"], budget, depth + 1)
        if b != c:
            raise IndependentVerificationError("transitivity middle expressions differ")
        return a, d
    if tag in ("congr-add", "congr-mul"):
        obj = _tagged(node, tag, {"left", "right"})
        a, b = _proof(obj["left"], budget, depth + 1)
        c, d = _proof(obj["right"], budget, depth + 1)
        constructor = "add" if tag == "congr-add" else "mul"
        return (constructor, a, c), (constructor, b, d)
    if tag == "congr-neg":
        obj = _tagged(node, tag, {"proof"})
        a, b = _proof(obj["proof"], budget, depth + 1)
        return ("neg", a), ("neg", b)
    if tag == "normalize":
        obj = _tagged(node, tag, {"left", "right", "normal_form"})
        left_ast, left_value = _expression(obj["left"], budget, depth + 1)
        right_ast, right_value = _expression(obj["right"], budget, depth + 1)
        claimed = _rational(obj["normal_form"])
        if left_value != right_value or left_value != claimed:
            raise IndependentVerificationError("normalization certificate is false")
        return left_ast, right_ast
    raise IndependentVerificationError(f"unknown proof rule: {tag}")


def verify_proof_bytes(data: bytes | str) -> IndependentResult:
    """Verify canonical proof-object v1 without calling the primary checker."""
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
            parse_int=_parse_int,
        )
    except IndependentVerificationError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise IndependentVerificationError("invalid proof-object JSON") from exc
    if not isinstance(document, dict) or _canonical(document) != raw:
        raise IndependentVerificationError("document is not canonical UTF-8 JSON")
    obj = _object(
        document, {"format", "version", "kernel", "statement", "proof", "sha256"},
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

    budget = _Budget()
    statement = _tagged(obj["statement"], "q-equality", {"left", "right"})
    left_ast, _ = _expression(statement["left"], budget)
    right_ast, _ = _expression(statement["right"], budget)
    proof_left, proof_right = _proof(obj["proof"], budget)
    if (proof_left, proof_right) != (left_ast, right_ast):
        raise IndependentVerificationError("proof judgment differs from declared statement")
    return IndependentResult(left_ast, right_ast, KERNEL, digest)


__all__ = ["IndependentVerificationError", "IndependentResult", "verify_proof_bytes"]
