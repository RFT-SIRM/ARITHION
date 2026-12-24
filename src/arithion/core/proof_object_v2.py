"""Canonical proof-object v2 codec for conditional Q equalities.

The v1 codec remains separate and unchanged. Version 2 binds the complete
ordered variable table and assumption context to the statement and proof.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import re
from typing import Any

from arithion.core.proof_kernel_v2 import (
    KERNEL_ID, MAX_CHECK_NODES, MAX_INTEGER_DIGITS, MAX_TREE_DEPTH,
    MAX_VARIABLES, Assume, CongrAdd, CongrMul, CongrNeg, Equality, Expr,
    Normalize, Proof, ProofCheckError, ProofContext, QAdd, QConst, QMul,
    QNeg, QVar, Rational, Refl, Symm, Trans, check_proof,
)

PROOF_FORMAT = "arithion-proof-object"
PROOF_VERSION = 2
MAX_PROOF_BYTES = 2 * 1024 * 1024
_INTEGER_TEXT = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
_SHA256_TEXT = re.compile(r"[0-9a-f]{64}\Z")
_VARIABLE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}\Z")
_DECIMAL_CHUNK_BASE = 10 ** 9
_MAX_INTEGER_ABS = 10 ** MAX_INTEGER_DIGITS


class ProofObjectError(ValueError):
    """A v2 proof object is malformed, noncanonical, unsupported, or rejected."""


@dataclass(frozen=True)
class VerifiedProof:
    context: ProofContext
    statement: Equality
    proof: Proof
    kernel_id: str
    digest_sha256: str

    @property
    def is_conditional(self) -> bool:
        return bool(self.context.assumptions)


@dataclass
class _Budget:
    count: int = 0

    def visit(self, depth: int, where: str) -> None:
        if depth > MAX_TREE_DEPTH:
            raise ProofObjectError(f"{where} exceeds maximum depth {MAX_TREE_DEPTH}")
        self.count += 1
        if self.count > MAX_CHECK_NODES:
            raise ProofObjectError(f"combined proof-object node budget exceeds {MAX_CHECK_NODES}")


def _canonical_bytes(value: Any) -> bytes:
    try:
        return json.dumps(
            value, ensure_ascii=False, allow_nan=False,
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise ProofObjectError(f"document cannot be canonically encoded: {exc}") from exc


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProofObjectError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _reject_float(_: str) -> None:
    raise ProofObjectError("JSON floating-point values are not permitted")


def _reject_constant(value: str) -> None:
    raise ProofObjectError(f"non-standard JSON constant {value!r} is not permitted")


def _parse_json_integer(value: str) -> int:
    # The only JSON numbers are version and bounded non-negative indices.
    if len(value.lstrip("-")) > 16:
        raise ProofObjectError("JSON integer token is too large")
    return int(value)


def _expect_object(value: Any, fields: set[str], where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProofObjectError(f"{where} must be an object")
    actual = set(value)
    if actual != fields:
        raise ProofObjectError(
            f"{where} fields mismatch (missing={sorted(fields - actual)}, "
            f"unknown={sorted(actual - fields)})"
        )
    return value


def _expect_tag(value: Any, tag: str, fields: set[str]) -> dict[str, Any]:
    obj = _expect_object(value, fields | {"tag"}, f"{tag} node")
    if obj["tag"] != tag:
        raise ProofObjectError(f"expected {tag!r} node")
    return obj


def _format_integer(value: int) -> str:
    if value == 0:
        return "0"
    negative = value < 0
    remaining = abs(value)
    chunks: list[int] = []
    while remaining:
        remaining, chunk = divmod(remaining, _DECIMAL_CHUNK_BASE)
        chunks.append(chunk)
    most_significant = str(chunks.pop())
    tail = "".join(f"{chunk:09d}" for chunk in reversed(chunks))
    return ("-" if negative else "") + most_significant + tail


def _parse_integer(value: str) -> int:
    negative = value.startswith("-")
    digits = value[1:] if negative else value
    first_width = len(digits) % 9 or 9
    result = int(digits[:first_width])
    for offset in range(first_width, len(digits), 9):
        result = result * _DECIMAL_CHUNK_BASE + int(digits[offset:offset + 9])
    return -result if negative else result


def _encode_integer(value: int, label: str) -> str:
    if type(value) is not int:
        raise ProofObjectError(f"{label} must be an integer")
    if abs(value) >= _MAX_INTEGER_ABS:
        raise ProofObjectError(f"{label} exceeds the {MAX_INTEGER_DIGITS}-digit limit")
    return _format_integer(value)


def _decode_integer(value: Any, label: str) -> int:
    if not isinstance(value, str) or _INTEGER_TEXT.fullmatch(value) is None:
        raise ProofObjectError(f"{label} must be a canonical decimal integer string")
    digits = value[1:] if value.startswith("-") else value
    if len(digits) > MAX_INTEGER_DIGITS:
        raise ProofObjectError(f"{label} exceeds the {MAX_INTEGER_DIGITS}-digit limit")
    return _parse_integer(value)


def _encode_rational(value: Rational) -> dict[str, str]:
    if type(value) is not Rational:
        raise ProofObjectError("expected a v0.2 Rational value")
    numerator = _encode_integer(value.numerator, "rational numerator")
    denominator = _encode_integer(value.denominator, "rational denominator")
    if value.denominator <= 0:
        raise ProofObjectError("rational denominator must be positive")
    return {"tag": "q", "numerator": numerator, "denominator": denominator}


def _decode_rational(value: Any) -> Rational:
    obj = _expect_tag(value, "q", {"numerator", "denominator"})
    numerator = _decode_integer(obj["numerator"], "rational numerator")
    denominator = _decode_integer(obj["denominator"], "rational denominator")
    try:
        return Rational(numerator, denominator)
    except ProofCheckError as exc:
        raise ProofObjectError(f"invalid canonical rational: {exc}") from exc


def _encode_expression(expression: Expr, budget: _Budget, depth: int = 0) -> dict[str, Any]:
    budget.visit(depth, "expression")
    if type(expression) is QConst:
        return {"tag": "q-const", "value": _encode_rational(expression.value)}
    if type(expression) is QVar:
        return {"tag": "q-var", "index": expression.index}
    if type(expression) is QAdd:
        return {
            "tag": "q-add",
            "left": _encode_expression(expression.left, budget, depth + 1),
            "right": _encode_expression(expression.right, budget, depth + 1),
        }
    if type(expression) is QMul:
        return {
            "tag": "q-mul",
            "left": _encode_expression(expression.left, budget, depth + 1),
            "right": _encode_expression(expression.right, budget, depth + 1),
        }
    if type(expression) is QNeg:
        return {"tag": "q-neg", "value": _encode_expression(expression.value, budget, depth + 1)}
    raise ProofObjectError(f"unsupported expression node {type(expression).__name__}")


def _encode_equality(equality: Equality, budget: _Budget) -> dict[str, Any]:
    if type(equality) is not Equality:
        raise ProofObjectError("context assumptions must be Equality values")
    return {
        "tag": "q-equality",
        "left": _encode_expression(equality.left, budget),
        "right": _encode_expression(equality.right, budget),
    }


def _encode_context(context: ProofContext, budget: _Budget) -> dict[str, Any]:
    return {
        "variables": list(context.variables),
        "assumptions": [_encode_equality(item, budget) for item in context.assumptions],
    }


def _encode_proof(proof: Proof, budget: _Budget, depth: int = 0) -> dict[str, Any]:
    budget.visit(depth, "proof")
    if type(proof) is Refl:
        return {"tag": "refl", "expression": _encode_expression(proof.expression, budget, depth + 1)}
    if type(proof) is Assume:
        return {"tag": "assume", "index": proof.index}
    if type(proof) is Symm:
        return {"tag": "symm", "proof": _encode_proof(proof.proof, budget, depth + 1)}
    if type(proof) is Trans:
        return {
            "tag": "trans",
            "first": _encode_proof(proof.first, budget, depth + 1),
            "second": _encode_proof(proof.second, budget, depth + 1),
        }
    if type(proof) is CongrAdd:
        return {
            "tag": "congr-add",
            "left": _encode_proof(proof.left, budget, depth + 1),
            "right": _encode_proof(proof.right, budget, depth + 1),
        }
    if type(proof) is CongrMul:
        return {
            "tag": "congr-mul",
            "left": _encode_proof(proof.left, budget, depth + 1),
            "right": _encode_proof(proof.right, budget, depth + 1),
        }
    if type(proof) is CongrNeg:
        return {"tag": "congr-neg", "proof": _encode_proof(proof.proof, budget, depth + 1)}
    if type(proof) is Normalize:
        return {
            "tag": "normalize",
            "left": _encode_expression(proof.left, budget, depth + 1),
            "right": _encode_expression(proof.right, budget, depth + 1),
            "normal_form": _encode_rational(proof.normal_form),
        }
    raise ProofObjectError(f"unsupported proof rule {type(proof).__name__}")


def _canonical_body(
    context: ProofContext,
    statement: Equality,
    proof: Proof,
) -> dict[str, Any]:
    budget = _Budget()
    encoded_context = _encode_context(context, budget)
    encoded_statement = _encode_equality(statement, budget)
    encoded_proof = _encode_proof(proof, budget)
    return {
        "format": PROOF_FORMAT,
        "version": PROOF_VERSION,
        "kernel": KERNEL_ID,
        "context": encoded_context,
        "statement": encoded_statement,
        "proof": encoded_proof,
    }


def dumps_proof(context: ProofContext, proof: Proof) -> bytes:
    """Check and encode a conditional proof as canonical proof-object v2 bytes."""
    try:
        statement = check_proof(context, proof)
    except ProofCheckError as exc:
        raise ProofObjectError(f"kernel rejected proof: {exc}") from exc
    body = _canonical_body(context, statement, proof)
    digest = hashlib.sha256(_canonical_bytes(body)).hexdigest()
    document = dict(body)
    document["sha256"] = digest
    encoded = _canonical_bytes(document)
    if len(encoded) > MAX_PROOF_BYTES:
        raise ProofObjectError(f"proof object exceeds {MAX_PROOF_BYTES} bytes")
    return encoded


def _parse_document(data: bytes | str) -> dict[str, Any]:
    if isinstance(data, str):
        try:
            raw = data.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ProofObjectError("proof object is not valid UTF-8 text") from exc
    elif isinstance(data, bytes):
        raw = data
    else:
        raise ProofObjectError("proof object must be bytes or str")
    if len(raw) > MAX_PROOF_BYTES:
        raise ProofObjectError(f"proof object exceeds {MAX_PROOF_BYTES} bytes")
    try:
        document = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_unique_object,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
            parse_int=_parse_json_integer,
        )
    except ProofObjectError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise ProofObjectError(f"invalid proof-object JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise ProofObjectError("proof-object envelope must be an object")
    if _canonical_bytes(document) != raw:
        raise ProofObjectError("proof object is not in canonical byte form")
    return document


def _decode_variables(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ProofObjectError("context.variables must be an array")
    if len(value) > MAX_VARIABLES:
        raise ProofObjectError(f"variable table exceeds {MAX_VARIABLES} entries")
    variables: list[str] = []
    previous = None
    for name in value:
        if not isinstance(name, str) or _VARIABLE_NAME.fullmatch(name) is None:
            raise ProofObjectError("variable names must be non-empty ASCII identifiers of at most 128 characters")
        if previous is not None and name <= previous:
            raise ProofObjectError("variable names must be unique and sorted in ascending ASCII order")
        variables.append(name)
        previous = name
    return tuple(variables)


def _decode_expression(value: Any, variable_count: int, budget: _Budget, depth: int = 0) -> Expr:
    budget.visit(depth, "expression")
    if not isinstance(value, dict) or not isinstance(value.get("tag"), str):
        raise ProofObjectError("expression must be a tagged object")
    tag = value["tag"]
    if tag == "q-const":
        obj = _expect_tag(value, tag, {"value"})
        return QConst(_decode_rational(obj["value"]))
    if tag == "q-var":
        obj = _expect_tag(value, tag, {"index"})
        index = obj["index"]
        if type(index) is not int:
            raise ProofObjectError("variable index must be an integer, not Boolean")
        if index < 0 or index >= variable_count:
            raise ProofObjectError("variable index is outside the variable table")
        return QVar(index)
    if tag == "q-add":
        obj = _expect_tag(value, tag, {"left", "right"})
        return QAdd(
            _decode_expression(obj["left"], variable_count, budget, depth + 1),
            _decode_expression(obj["right"], variable_count, budget, depth + 1),
        )
    if tag == "q-mul":
        obj = _expect_tag(value, tag, {"left", "right"})
        return QMul(
            _decode_expression(obj["left"], variable_count, budget, depth + 1),
            _decode_expression(obj["right"], variable_count, budget, depth + 1),
        )
    if tag == "q-neg":
        obj = _expect_tag(value, tag, {"value"})
        return QNeg(_decode_expression(obj["value"], variable_count, budget, depth + 1))
    raise ProofObjectError(f"unknown expression tag {tag!r}")


def _decode_equality(value: Any, variable_count: int, budget: _Budget) -> Equality:
    obj = _expect_tag(value, "q-equality", {"left", "right"})
    return Equality(
        _decode_expression(obj["left"], variable_count, budget),
        _decode_expression(obj["right"], variable_count, budget),
    )


def _decode_context(value: Any, budget: _Budget) -> ProofContext:
    obj = _expect_object(value, {"variables", "assumptions"}, "context")
    variables = _decode_variables(obj["variables"])
    if not isinstance(obj["assumptions"], list):
        raise ProofObjectError("context.assumptions must be an array")
    assumptions = tuple(
        _decode_equality(item, len(variables), budget)
        for item in obj["assumptions"]
    )
    return ProofContext(variables, assumptions)


def _decode_proof(value: Any, variable_count: int, budget: _Budget, depth: int = 0) -> Proof:
    budget.visit(depth, "proof")
    if not isinstance(value, dict) or not isinstance(value.get("tag"), str):
        raise ProofObjectError("proof node must be tagged")
    tag = value["tag"]
    if tag == "refl":
        obj = _expect_tag(value, tag, {"expression"})
        return Refl(_decode_expression(obj["expression"], variable_count, budget, depth + 1))
    if tag == "assume":
        obj = _expect_tag(value, tag, {"index"})
        index = obj["index"]
        if type(index) is not int:
            raise ProofObjectError("assumption index must be an integer, not Boolean")
        return Assume(index)
    if tag == "symm":
        obj = _expect_tag(value, tag, {"proof"})
        return Symm(_decode_proof(obj["proof"], variable_count, budget, depth + 1))
    if tag == "trans":
        obj = _expect_tag(value, tag, {"first", "second"})
        return Trans(
            _decode_proof(obj["first"], variable_count, budget, depth + 1),
            _decode_proof(obj["second"], variable_count, budget, depth + 1),
        )
    if tag == "congr-add":
        obj = _expect_tag(value, tag, {"left", "right"})
        return CongrAdd(
            _decode_proof(obj["left"], variable_count, budget, depth + 1),
            _decode_proof(obj["right"], variable_count, budget, depth + 1),
        )
    if tag == "congr-mul":
        obj = _expect_tag(value, tag, {"left", "right"})
        return CongrMul(
            _decode_proof(obj["left"], variable_count, budget, depth + 1),
            _decode_proof(obj["right"], variable_count, budget, depth + 1),
        )
    if tag == "congr-neg":
        obj = _expect_tag(value, tag, {"proof"})
        return CongrNeg(_decode_proof(obj["proof"], variable_count, budget, depth + 1))
    if tag == "normalize":
        obj = _expect_tag(value, tag, {"left", "right", "normal_form"})
        return Normalize(
            _decode_expression(obj["left"], variable_count, budget, depth + 1),
            _decode_expression(obj["right"], variable_count, budget, depth + 1),
            _decode_rational(obj["normal_form"]),
        )
    raise ProofObjectError(f"unknown proof rule tag {tag!r}")


def loads_proof(data: bytes | str) -> VerifiedProof:
    """Decode proof-object v2, rerun its named kernel, and preserve its context."""
    obj = _expect_object(
        _parse_document(data),
        {"format", "version", "kernel", "context", "statement", "proof", "sha256"},
        "proof-object envelope",
    )
    if obj["format"] != PROOF_FORMAT:
        raise ProofObjectError(f"unsupported proof format {obj['format']!r}")
    if type(obj["version"]) is not int or obj["version"] != PROOF_VERSION:
        raise ProofObjectError(f"unsupported proof-object version {obj['version']!r}")
    if obj["kernel"] != KERNEL_ID:
        raise ProofObjectError(f"unsupported proof kernel identifier {obj['kernel']!r}")
    digest = obj["sha256"]
    if not isinstance(digest, str) or _SHA256_TEXT.fullmatch(digest) is None:
        raise ProofObjectError("sha256 must be 64 lowercase hexadecimal characters")
    body = {key: value for key, value in obj.items() if key != "sha256"}
    expected_digest = hashlib.sha256(_canonical_bytes(body)).hexdigest()
    if not hmac.compare_digest(digest, expected_digest):
        raise ProofObjectError("proof-object SHA-256 digest mismatch")

    budget = _Budget()
    context = _decode_context(obj["context"], budget)
    statement = _decode_equality(obj["statement"], len(context.variables), budget)
    proof = _decode_proof(obj["proof"], len(context.variables), budget)
    try:
        checked_statement = check_proof(context, proof)
    except ProofCheckError as exc:
        raise ProofObjectError(f"proof kernel rejected proof object: {exc}") from exc
    if checked_statement != statement:
        raise ProofObjectError("proof-derived equality does not match the declared statement")
    return VerifiedProof(context, checked_statement, proof, KERNEL_ID, digest)


__all__ = [
    "PROOF_FORMAT", "PROOF_VERSION", "KERNEL_ID", "MAX_PROOF_BYTES",
    "ProofObjectError", "VerifiedProof", "dumps_proof", "loads_proof",
]
