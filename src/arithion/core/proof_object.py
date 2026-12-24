"""Canonical proof-object v1 for the closed Q-equality kernel.

This codec is separate from the general-purpose core serializer. It records a
proposition and proof tree, then verifies both with the exact named kernel.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import re
from typing import Any

from arithion.core.proof_kernel import (
    MAX_CHECK_NODES, MAX_INTEGER_DIGITS, MAX_TREE_DEPTH,
    CongrAdd, CongrMul, CongrNeg, Equality, Normalize, Proof, ProofCheckError,
    QAdd, QConst, QExpr, QMul, QNeg, Rational, Refl, Symm, Trans, check_proof,
)

PROOF_FORMAT = "arithion-proof-object"
PROOF_VERSION = 1
KERNEL_ID = "arithion-q-equality/0.1"
MAX_PROOF_BYTES = 2 * 1024 * 1024
_INTEGER_TEXT = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
_SHA256_TEXT = re.compile(r"[0-9a-f]{64}\Z")
_DECIMAL_CHUNK_BASE = 10 ** 9


class ProofObjectError(ValueError):
    """A proof object is malformed, noncanonical, unsupported, or rejected."""


@dataclass(frozen=True)
class VerifiedProof:
    """A proof document accepted by the named kernel fragment."""

    statement: Equality
    proof: Proof
    kernel_id: str
    digest_sha256: str


@dataclass
class _Budget:
    count: int = 0

    def visit(self, depth: int, label: str) -> None:
        if depth > MAX_TREE_DEPTH:
            raise ProofObjectError(f"{label} exceeds maximum depth {MAX_TREE_DEPTH}")
        self.count += 1
        if self.count > MAX_CHECK_NODES:
            raise ProofObjectError(f"proof object exceeds node budget {MAX_CHECK_NODES}")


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


def _expect_object(value: Any, keys: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProofObjectError(f"{label} must be an object")
    actual = set(value)
    if actual != keys:
        raise ProofObjectError(
            f"{label} fields mismatch "
            f"(missing={sorted(keys - actual)}, unknown={sorted(actual - keys)})"
        )
    return value


def _expect_tag(value: Any, tag: str, fields: set[str]) -> dict[str, Any]:
    obj = _expect_object(value, fields | {"tag"}, f"{tag} node")
    if obj["tag"] != tag:
        raise ProofObjectError(f"expected node tag {tag!r}")
    return obj


def _format_integer(value: int) -> str:
    """Format a bounded integer without the process-wide int-to-string limit."""
    if value == 0:
        return "0"
    negative = value < 0
    remaining = abs(value)
    chunks = []
    while remaining:
        remaining, chunk = divmod(remaining, _DECIMAL_CHUNK_BASE)
        chunks.append(chunk)
    most_significant = str(chunks.pop())
    tail = "".join(f"{chunk:09d}" for chunk in reversed(chunks))
    return ("-" if negative else "") + most_significant + tail


def _parse_integer(value: str) -> int:
    """Parse canonical decimal digits in chunks of at most nine characters."""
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
    if abs(value) >= 10 ** MAX_INTEGER_DIGITS:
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
        raise ProofObjectError("expected a kernel Rational value")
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


def _encode_expression(expression: QExpr, depth: int = 0) -> dict[str, Any]:
    if depth > MAX_TREE_DEPTH:
        raise ProofObjectError("expression exceeds maximum serialization depth")
    if type(expression) is QConst:
        return {"tag": "q-const", "value": _encode_rational(expression.value)}
    if type(expression) is QAdd:
        return {
            "tag": "q-add",
            "left": _encode_expression(expression.left, depth + 1),
            "right": _encode_expression(expression.right, depth + 1),
        }
    if type(expression) is QMul:
        return {
            "tag": "q-mul",
            "left": _encode_expression(expression.left, depth + 1),
            "right": _encode_expression(expression.right, depth + 1),
        }
    if type(expression) is QNeg:
        return {"tag": "q-neg", "value": _encode_expression(expression.value, depth + 1)}
    raise ProofObjectError(f"unsupported expression node {type(expression).__name__}")


def _decode_expression(value: Any, budget: _Budget, depth: int = 0) -> QExpr:
    budget.visit(depth, "expression")
    if not isinstance(value, dict) or not isinstance(value.get("tag"), str):
        raise ProofObjectError("expression must be a tagged object")
    tag = value["tag"]
    if tag == "q-const":
        obj = _expect_tag(value, tag, {"value"})
        return QConst(_decode_rational(obj["value"]))
    if tag == "q-add":
        obj = _expect_tag(value, tag, {"left", "right"})
        return QAdd(
            _decode_expression(obj["left"], budget, depth + 1),
            _decode_expression(obj["right"], budget, depth + 1),
        )
    if tag == "q-mul":
        obj = _expect_tag(value, tag, {"left", "right"})
        return QMul(
            _decode_expression(obj["left"], budget, depth + 1),
            _decode_expression(obj["right"], budget, depth + 1),
        )
    if tag == "q-neg":
        obj = _expect_tag(value, tag, {"value"})
        return QNeg(_decode_expression(obj["value"], budget, depth + 1))
    raise ProofObjectError(f"unknown expression tag {tag!r}")


def _encode_proof(proof: Proof, depth: int = 0) -> dict[str, Any]:
    if depth > MAX_TREE_DEPTH:
        raise ProofObjectError("proof tree exceeds maximum serialization depth")
    if type(proof) is Refl:
        return {"tag": "refl", "expression": _encode_expression(proof.expression)}
    if type(proof) is Symm:
        return {"tag": "symm", "proof": _encode_proof(proof.proof, depth + 1)}
    if type(proof) is Trans:
        return {
            "tag": "trans",
            "first": _encode_proof(proof.first, depth + 1),
            "second": _encode_proof(proof.second, depth + 1),
        }
    if type(proof) is CongrAdd:
        return {
            "tag": "congr-add",
            "left": _encode_proof(proof.left, depth + 1),
            "right": _encode_proof(proof.right, depth + 1),
        }
    if type(proof) is CongrMul:
        return {
            "tag": "congr-mul",
            "left": _encode_proof(proof.left, depth + 1),
            "right": _encode_proof(proof.right, depth + 1),
        }
    if type(proof) is CongrNeg:
        return {"tag": "congr-neg", "proof": _encode_proof(proof.proof, depth + 1)}
    if type(proof) is Normalize:
        return {
            "tag": "normalize",
            "left": _encode_expression(proof.left),
            "right": _encode_expression(proof.right),
            "normal_form": _encode_rational(proof.normal_form),
        }
    raise ProofObjectError(f"unknown proof rule {type(proof).__name__}")


def _decode_proof(value: Any, budget: _Budget, depth: int = 0) -> Proof:
    budget.visit(depth, "proof")
    if not isinstance(value, dict) or not isinstance(value.get("tag"), str):
        raise ProofObjectError("proof node must be a tagged object")
    tag = value["tag"]
    if tag == "refl":
        obj = _expect_tag(value, tag, {"expression"})
        return Refl(_decode_expression(obj["expression"], budget, depth + 1))
    if tag == "symm":
        obj = _expect_tag(value, tag, {"proof"})
        return Symm(_decode_proof(obj["proof"], budget, depth + 1))
    if tag == "trans":
        obj = _expect_tag(value, tag, {"first", "second"})
        return Trans(
            _decode_proof(obj["first"], budget, depth + 1),
            _decode_proof(obj["second"], budget, depth + 1),
        )
    if tag == "congr-add":
        obj = _expect_tag(value, tag, {"left", "right"})
        return CongrAdd(
            _decode_proof(obj["left"], budget, depth + 1),
            _decode_proof(obj["right"], budget, depth + 1),
        )
    if tag == "congr-mul":
        obj = _expect_tag(value, tag, {"left", "right"})
        return CongrMul(
            _decode_proof(obj["left"], budget, depth + 1),
            _decode_proof(obj["right"], budget, depth + 1),
        )
    if tag == "congr-neg":
        obj = _expect_tag(value, tag, {"proof"})
        return CongrNeg(_decode_proof(obj["proof"], budget, depth + 1))
    if tag == "normalize":
        obj = _expect_tag(value, tag, {"left", "right", "normal_form"})
        return Normalize(
            _decode_expression(obj["left"], budget, depth + 1),
            _decode_expression(obj["right"], budget, depth + 1),
            _decode_rational(obj["normal_form"]),
        )
    raise ProofObjectError(f"unknown proof rule tag {tag!r}")


def _canonical_body(statement: Equality, proof: Proof) -> dict[str, Any]:
    return {
        "format": PROOF_FORMAT,
        "version": PROOF_VERSION,
        "kernel": KERNEL_ID,
        "statement": {
            "tag": "q-equality",
            "left": _encode_expression(statement.left),
            "right": _encode_expression(statement.right),
        },
        "proof": _encode_proof(proof),
    }


def dumps_proof(proof: Proof) -> bytes:
    """Check and encode a proof as canonical proof-object v1 bytes."""
    try:
        statement = check_proof(proof)
    except ProofCheckError as exc:
        raise ProofObjectError(f"kernel rejected proof: {exc}") from exc
    body = _canonical_body(statement, proof)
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


def loads_proof(data: bytes | str) -> VerifiedProof:
    """Parse a proof object and rerun its named kernel before accepting it."""
    obj = _expect_object(
        _parse_document(data),
        {"format", "version", "kernel", "statement", "proof", "sha256"},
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

    statement_obj = _expect_tag(obj["statement"], "q-equality", {"left", "right"})
    budget = _Budget()
    statement = Equality(
        _decode_expression(statement_obj["left"], budget),
        _decode_expression(statement_obj["right"], budget),
    )
    proof = _decode_proof(obj["proof"], budget)
    try:
        checked_statement = check_proof(proof)
    except ProofCheckError as exc:
        raise ProofObjectError(f"proof kernel rejected proof object: {exc}") from exc
    if checked_statement != statement:
        raise ProofObjectError("proof-derived equality does not match the declared statement")

    return VerifiedProof(checked_statement, proof, KERNEL_ID, digest)


__all__ = [
    "PROOF_FORMAT", "PROOF_VERSION", "KERNEL_ID", "MAX_PROOF_BYTES",
    "ProofObjectError", "VerifiedProof", "dumps_proof", "loads_proof",
]
