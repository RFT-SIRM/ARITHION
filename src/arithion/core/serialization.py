"""Canonical versioned serialization for Arithion core types, values, and terms.

This is a strict data-interchange format, not a proof certificate. Decoding
constructs only allow-listed Arithion objects and never imports names from input.
"""
from __future__ import annotations

import json
import re
from fractions import Fraction
from typing import Any

from arithion.core.checker import infer
from arithion.core.terms import (
    Add, Adjoint, ApplyLinearMap, ApplyTensorMap, ApplyTensorSpaceMap,
    ComposeLinearMaps, ComposeTensorMaps, ComposeTensorSpaceMaps,
    Conjugate, Const, Div, Equal, Let, Lambda, ApplyFunction, Mul, PowInt, ScaleTensorVector, ScaleVector, Var,
    TensorProductMaps, TensorProductVectors, Trace, VectorIndex,
)
from arithion.core.types import (
    RAT, GAUSSIAN_RAT, BoolType, FiniteIndexType, FunctionType, GaussianRatType,
    LinearMapType, MatrixType, RatType, TensorLinearMapType,
    TensorSpaceMapType, TensorUnitType, TensorVectorType, Type, VectorType,
)
from arithion.domains.gaussian import GaussianRational
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import (
    TensorLinearMap, TensorShape, TensorSpaceMap, TensorUnitShape,
    TensorUnitValue, TensorVector, UNIT_SHAPE,
)
from arithion.domains.vector import FiniteIndex, Vector

FORMAT = "arithion-core"
VERSION = 1
TERM_BINDING_VERSION = 2
TYPE_FUNCTION_VERSION = 2
TERM_FUNCTION_VERSION = 3
TERM_ARITHMETIC_VERSION = 4
MAX_DOCUMENT_BYTES = 8 * 1024 * 1024
MAX_INTEGER_DIGITS = 4096
_MAX_INTEGER_ABS = 10 ** MAX_INTEGER_DIGITS
_DECIMAL_CHUNK_BASE = 10 ** 9
_INTEGER_TEXT = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")


class SerializationError(ValueError):
    """Raised for unsupported objects or malformed/noncanonical wire data."""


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
    """Parse canonical decimal digits in small chunks, independent of sys limits."""
    negative = value.startswith("-")
    digits = value[1:] if negative else value
    first_width = len(digits) % 9 or 9
    result = int(digits[:first_width])
    for offset in range(first_width, len(digits), 9):
        result = result * _DECIMAL_CHUNK_BASE + int(digits[offset:offset + 9])
    return -result if negative else result


def _int_text(value: int, label: str) -> str:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SerializationError(f"{label} must be an integer")
    if abs(value) >= _MAX_INTEGER_ABS:
        raise SerializationError(f"{label} exceeds the {MAX_INTEGER_DIGITS}-digit limit")
    return _format_integer(value)


def _read_int(value: Any, label: str, *, minimum: int | None = None) -> int:
    if not isinstance(value, str) or _INTEGER_TEXT.fullmatch(value) is None:
        raise SerializationError(f"{label} must be a canonical decimal integer string")
    digits = value[1:] if value.startswith("-") else value
    if len(digits) > MAX_INTEGER_DIGITS:
        raise SerializationError(f"{label} exceeds the {MAX_INTEGER_DIGITS}-digit limit")
    result = _parse_integer(value)
    if minimum is not None and result < minimum:
        raise SerializationError(f"{label} must be at least {minimum}")
    return result


def _expect_object(value: Any, keys: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SerializationError(f"{label} must be an object")
    actual = set(value)
    if actual != keys:
        raise SerializationError(
            f"{label} fields mismatch (missing={sorted(keys - actual)}, unknown={sorted(actual - keys)})"
        )
    return value


def _expect_tag(value: Any, tag: str, keys: set[str]) -> dict[str, Any]:
    obj = _expect_object(value, keys | {"tag"}, f"{tag} object")
    if obj["tag"] != tag:
        raise SerializationError(f"expected tag {tag!r}")
    return obj


def _canonical_bytes(value: Any) -> bytes:
    try:
        return json.dumps(
            value, ensure_ascii=False, allow_nan=False,
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise SerializationError(f"value is not canonically JSON-serializable: {exc}") from exc


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise SerializationError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _reject_float(_: str) -> None:
    raise SerializationError("JSON floating-point numbers are not permitted")


def _reject_constant(value: str) -> None:
    raise SerializationError(f"non-standard JSON constant {value!r} is not permitted")


def _parse_document(data: bytes | str, expected_kind: str, *,
                    allowed_versions: tuple[int, ...] = (VERSION,),
                    with_version: bool = False) -> Any:
    if isinstance(data, str):
        try:
            raw = data.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise SerializationError("document is not valid UTF-8 text") from exc
    elif isinstance(data, bytes):
        raw = data
    else:
        raise TypeError("serialized input must be bytes or str")
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise SerializationError("serialized document exceeds the size limit")
    try:
        document = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_unique_object,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except SerializationError:
        raise
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise SerializationError(f"invalid serialized document: {exc}") from exc
    envelope = _expect_object(
        document, {"format", "version", "kind", "payload"}, "document envelope"
    )
    if envelope["format"] != FORMAT:
        raise SerializationError(f"unsupported format identifier {envelope['format']!r}")
    version = envelope["version"]
    if type(version) is not int or version not in allowed_versions:
        raise SerializationError(f"unsupported serialization version {version!r}")
    if envelope["kind"] != expected_kind:
        raise SerializationError(f"expected document kind {expected_kind!r}")
    if _canonical_bytes(document) != raw:
        raise SerializationError("document is valid JSON but not in canonical byte form")
    payload = envelope["payload"]
    return (payload, version) if with_version else payload


def _document(kind: str, payload: Any, *, version: int = VERSION) -> bytes:
    return _canonical_bytes({
        "format": FORMAT, "version": version, "kind": kind, "payload": payload,
    })


def _encode_rational(value: Fraction) -> dict[str, str]:
    if type(value) is not Fraction:
        raise SerializationError("Q values must be fractions")
    return {
        "tag": "q",
        "numerator": _int_text(value.numerator, "rational numerator"),
        "denominator": _int_text(value.denominator, "rational denominator"),
    }


def _decode_rational(value: Any) -> Fraction:
    obj = _expect_tag(value, "q", {"numerator", "denominator"})
    numerator = _read_int(obj["numerator"], "rational numerator")
    denominator = _read_int(obj["denominator"], "rational denominator", minimum=1)
    result = Fraction(numerator, denominator)
    if result.numerator != numerator or result.denominator != denominator:
        raise SerializationError("rational numerator/denominator pair is not reduced")
    return result


def _encode_scalar(value: Any, scalar_type: Type) -> dict[str, Any]:
    if isinstance(scalar_type, RatType):
        return _encode_rational(value)
    if isinstance(scalar_type, GaussianRatType):
        if type(value) is not GaussianRational:
            raise SerializationError("Q(i) value must be a GaussianRational")
        return {
            "tag": "qi",
            "real": _encode_rational(value.real),
            "imag": _encode_rational(value.imag),
        }
    raise SerializationError(f"unsupported scalar type {scalar_type!r}")


def _decode_scalar(value: Any, scalar_type: Type) -> Any:
    if isinstance(scalar_type, RatType):
        return _decode_rational(value)
    if isinstance(scalar_type, GaussianRatType):
        obj = _expect_tag(value, "qi", {"real", "imag"})
        return GaussianRational(_decode_rational(obj["real"]), _decode_rational(obj["imag"]))
    raise SerializationError(f"unsupported scalar type {scalar_type!r}")


def _encode_type(type_: Type) -> dict[str, Any]:
    cls = type(type_)
    if cls is BoolType:
        return {"tag": "bool"}
    if cls is RatType:
        return {"tag": "rat"}
    if cls is GaussianRatType:
        return {"tag": "gaussian-rat"}
    if cls is FunctionType:
        return {"tag": "function", "domain": _encode_type(type_.domain),
                "codomain": _encode_type(type_.codomain)}
    if cls is FiniteIndexType:
        return {"tag": "finite-index", "size": _int_text(type_.size, "index size")}
    if cls is VectorType:
        return {"tag": "vector", "size": _int_text(type_.size, "vector size"), "element": _encode_type(type_.element)}
    if cls is MatrixType:
        return {
            "tag": "matrix", "rows": _int_text(type_.rows, "matrix rows"),
            "cols": _int_text(type_.cols, "matrix columns"), "element": _encode_type(type_.element),
        }
    if cls is LinearMapType:
        return {"tag": "linear-map", "domain": _encode_type(type_.domain), "codomain": _encode_type(type_.codomain)}
    if cls is TensorUnitType:
        return {"tag": "tensor-unit", "element": _encode_type(type_.element)}
    if cls is TensorVectorType:
        return {"tag": "tensor-vector", "left": _encode_type(type_.left), "right": _encode_type(type_.right)}
    if cls is TensorSpaceMapType:
        return {"tag": "tensor-space-map", "domain": _encode_type(type_.domain), "codomain": _encode_type(type_.codomain)}
    if cls is TensorLinearMapType:
        return {"tag": "tensor-linear-map", "left": _encode_type(type_.left), "right": _encode_type(type_.right)}
    raise SerializationError(f"unsupported type object {cls.__name__}")


def _decode_type(value: Any, allow_functions: bool = False) -> Type:
    if not isinstance(value, dict) or not isinstance(value.get("tag"), str):
        raise SerializationError("type descriptor must be a tagged object")
    tag = value["tag"]
    if tag in ("bool", "rat", "gaussian-rat"):
        _expect_tag(value, tag, set())
        if tag == "bool":
            return BoolType()
        if tag == "rat":
            return RAT
        return GAUSSIAN_RAT
    if tag == "function":
        if not allow_functions:
            raise SerializationError("function type requires type serialization version 2")
        obj = _expect_tag(value, tag, {"domain", "codomain"})
        return FunctionType(
            _decode_type(obj["domain"], allow_functions),
            _decode_type(obj["codomain"], allow_functions),
        )
    if tag == "finite-index":
        obj = _expect_tag(value, tag, {"size"})
        return FiniteIndexType(_read_int(obj["size"], "finite index size", minimum=1))
    if tag == "vector":
        obj = _expect_tag(value, tag, {"size", "element"})
        return VectorType(_read_int(obj["size"], "vector size", minimum=1), _decode_type(obj["element"], allow_functions))
    if tag == "matrix":
        obj = _expect_tag(value, tag, {"rows", "cols", "element"})
        return MatrixType(
            _read_int(obj["rows"], "matrix rows", minimum=1),
            _read_int(obj["cols"], "matrix columns", minimum=1),
            _decode_type(obj["element"], allow_functions),
        )
    if tag == "linear-map":
        obj = _expect_tag(value, tag, {"domain", "codomain"})
        return LinearMapType(_decode_type(obj["domain"], allow_functions), _decode_type(obj["codomain"], allow_functions))
    if tag == "tensor-unit":
        obj = _expect_tag(value, tag, {"element"})
        return TensorUnitType(_decode_type(obj["element"], allow_functions))
    if tag == "tensor-vector":
        obj = _expect_tag(value, tag, {"left", "right"})
        return TensorVectorType(_decode_type(obj["left"], allow_functions), _decode_type(obj["right"], allow_functions))
    if tag == "tensor-space-map":
        obj = _expect_tag(value, tag, {"domain", "codomain"})
        return TensorSpaceMapType(_decode_type(obj["domain"], allow_functions), _decode_type(obj["codomain"], allow_functions))
    if tag == "tensor-linear-map":
        obj = _expect_tag(value, tag, {"left", "right"})
        return TensorLinearMapType(_decode_type(obj["left"], allow_functions), _decode_type(obj["right"], allow_functions))
    raise SerializationError(f"unknown type tag {tag!r}")


def _encode_shape(shape: int | TensorShape | TensorUnitShape) -> dict[str, Any]:
    if type(shape) is int:
        if shape <= 0:
            raise SerializationError("tensor leaf dimensions must be positive")
        return {"tag": "leaf", "size": _int_text(shape, "tensor leaf size")}
    if isinstance(shape, TensorUnitShape):
        return {"tag": "unit"}
    if isinstance(shape, TensorShape):
        return {"tag": "tensor", "left": _encode_shape(shape.left), "right": _encode_shape(shape.right)}
    raise SerializationError(f"unsupported tensor shape {type(shape).__name__}")


def _decode_shape(value: Any) -> int | TensorShape | TensorUnitShape:
    if not isinstance(value, dict) or not isinstance(value.get("tag"), str):
        raise SerializationError("tensor shape must be a tagged object")
    tag = value["tag"]
    if tag == "unit":
        _expect_tag(value, tag, set())
        return UNIT_SHAPE
    if tag == "leaf":
        obj = _expect_tag(value, tag, {"size"})
        return _read_int(obj["size"], "tensor leaf size", minimum=1)
    if tag == "tensor":
        obj = _expect_tag(value, tag, {"left", "right"})
        return TensorShape(_decode_shape(obj["left"]), _decode_shape(obj["right"]))
    raise SerializationError(f"unknown tensor-shape tag {tag!r}")


def _shape_from_type(type_: Any) -> int | TensorShape | TensorUnitShape:
    if isinstance(type_, TensorUnitType):
        return UNIT_SHAPE
    if isinstance(type_, VectorType):
        return type_.size
    if isinstance(type_, TensorVectorType):
        return TensorShape(_shape_from_type(type_.left), _shape_from_type(type_.right))
    raise SerializationError(f"not a tensor-space type: {type_!r}")


def _encode_matrix(value: Matrix, rows: int, cols: int, scalar_type: Type) -> dict[str, Any]:
    if type(value) is not Matrix or value.shape != (rows, cols):
        raise SerializationError("matrix payload does not match its declared dimensions")
    return {
        "tag": "matrix-value",
        "rows": _int_text(rows, "matrix rows"),
        "cols": _int_text(cols, "matrix columns"),
        "data": [[_encode_scalar(cell, scalar_type) for cell in row] for row in value.data],
    }


def _decode_matrix(value: Any, rows: int, cols: int, scalar_type: Type) -> Matrix:
    obj = _expect_tag(value, "matrix-value", {"rows", "cols", "data"})
    if _read_int(obj["rows"], "matrix rows", minimum=1) != rows:
        raise SerializationError("matrix row count does not match its declared type")
    if _read_int(obj["cols"], "matrix columns", minimum=1) != cols:
        raise SerializationError("matrix column count does not match its declared type")
    data = obj["data"]
    if not isinstance(data, list) or len(data) != rows:
        raise SerializationError("matrix data has the wrong row count")
    result = []
    for row in data:
        if not isinstance(row, list) or len(row) != cols:
            raise SerializationError("matrix data has a noncanonical row width")
        result.append([_decode_scalar(cell, scalar_type) for cell in row])
    return Matrix(result)


def _encode_map_factor(value: Any, type_: Any) -> dict[str, Any]:
    if isinstance(type_, LinearMapType):
        if type(value) is not LinearMap:
            raise SerializationError("linear-map value does not match its declared type")
        return {
            "tag": "linear-map-value",
            "matrix": _encode_matrix(value.matrix, type_.codomain.size, type_.domain.size, type_.element),
        }
    if isinstance(type_, TensorLinearMapType):
        if type(value) is not TensorLinearMap:
            raise SerializationError("tensor-linear-map value does not match its declared type")
        return {
            "tag": "tensor-linear-map-value",
            "left": _encode_map_factor(value.left, type_.left),
            "right": _encode_map_factor(value.right, type_.right),
        }
    raise SerializationError(f"unsupported tensor-map factor type {type(type_).__name__}")


def _decode_map_factor(value: Any, type_: Any) -> Any:
    if isinstance(type_, LinearMapType):
        obj = _expect_tag(value, "linear-map-value", {"matrix"})
        return LinearMap(_decode_matrix(obj["matrix"], type_.codomain.size, type_.domain.size, type_.element))
    if isinstance(type_, TensorLinearMapType):
        obj = _expect_tag(value, "tensor-linear-map-value", {"left", "right"})
        return TensorLinearMap(
            _decode_map_factor(obj["left"], type_.left),
            _decode_map_factor(obj["right"], type_.right),
        )
    raise SerializationError(f"unsupported tensor-map factor type {type(type_).__name__}")


def _encode_value(value: Any, type_: Type) -> dict[str, Any]:
    if isinstance(type_, FunctionType):
        raise SerializationError("runtime function closures are not serializable")
    if isinstance(type_, (RatType, GaussianRatType)):
        return _encode_scalar(value, type_)
    if isinstance(type_, BoolType):
        if type(value) is not bool:
            raise SerializationError("Bool value must be a bool")
        return {"tag": "bool-value", "value": value}
    if isinstance(type_, FiniteIndexType):
        if type(value) is not FiniteIndex or value.size != type_.size:
            raise SerializationError("finite-index value does not match its declared type")
        return {"tag": "finite-index-value", "value": _int_text(value.value, "finite-index value"), "size": _int_text(value.size, "finite-index size")}
    if isinstance(type_, TensorUnitType):
        if type(value) is not TensorUnitValue:
            raise SerializationError("tensor-unit value must be TensorUnitValue")
        return {"tag": "tensor-unit-value", "value": _encode_scalar(value.value, type_.element)}
    if isinstance(type_, VectorType):
        if type(value) is not Vector or value.dimension != type_.size:
            raise SerializationError("vector payload does not match its declared type")
        return {"tag": "vector-value", "dimension": _int_text(value.dimension, "vector dimension"), "entries": [_encode_scalar(x, type_.element) for x in value.entries]}
    if isinstance(type_, MatrixType):
        return _encode_matrix(value, type_.rows, type_.cols, type_.element)
    if isinstance(type_, LinearMapType):
        return _encode_map_factor(value, type_)
    if isinstance(type_, TensorVectorType):
        if type(value) is not TensorVector:
            raise SerializationError("tensor-vector payload must be TensorVector")
        left = _shape_from_type(type_.left)
        right = _shape_from_type(type_.right)
        if value.left_dimension != left or value.right_dimension != right:
            raise SerializationError("tensor-vector factor tree does not match its declared type")
        return {
            "tag": "tensor-vector-value",
            "left_shape": _encode_shape(value.left_dimension),
            "right_shape": _encode_shape(value.right_dimension),
            "entries": [_encode_scalar(x, type_.element) for x in value.entries],
        }
    if isinstance(type_, TensorSpaceMapType):
        if type(value) is not TensorSpaceMap:
            raise SerializationError("structural-map payload must be TensorSpaceMap")
        domain, codomain = _shape_from_type(type_.domain), _shape_from_type(type_.codomain)
        if value.domain_shape != domain or value.codomain_shape != codomain:
            raise SerializationError("structural-map endpoints do not match their declared type")
        return {
            "tag": "tensor-space-map-value",
            "domain_shape": _encode_shape(value.domain_shape),
            "codomain_shape": _encode_shape(value.codomain_shape),
            "index_map": [_int_text(i, "structural-map index") for i in value.index_map],
        }
    if isinstance(type_, TensorLinearMapType):
        return _encode_map_factor(value, type_)
    raise SerializationError(f"unsupported value type {type(type_).__name__}")


def _decode_value(value: Any, type_: Type) -> Any:
    if isinstance(type_, (RatType, GaussianRatType)):
        return _decode_scalar(value, type_)
    if isinstance(type_, BoolType):
        obj = _expect_tag(value, "bool-value", {"value"})
        if type(obj["value"]) is not bool:
            raise SerializationError("Bool payload must contain a JSON boolean")
        return obj["value"]
    if isinstance(type_, FiniteIndexType):
        obj = _expect_tag(value, "finite-index-value", {"value", "size"})
        size = _read_int(obj["size"], "finite-index size", minimum=1)
        if size != type_.size:
            raise SerializationError("finite-index payload cardinality does not match its type")
        return FiniteIndex(_read_int(obj["value"], "finite-index value"), size)
    if isinstance(type_, TensorUnitType):
        obj = _expect_tag(value, "tensor-unit-value", {"value"})
        return TensorUnitValue(_decode_scalar(obj["value"], type_.element))
    if isinstance(type_, VectorType):
        obj = _expect_tag(value, "vector-value", {"dimension", "entries"})
        size = _read_int(obj["dimension"], "vector dimension", minimum=1)
        if size != type_.size or not isinstance(obj["entries"], list) or len(obj["entries"]) != size:
            raise SerializationError("vector payload does not match its declared dimension")
        return Vector(tuple(_decode_scalar(x, type_.element) for x in obj["entries"]))
    if isinstance(type_, MatrixType):
        return _decode_matrix(value, type_.rows, type_.cols, type_.element)
    if isinstance(type_, LinearMapType):
        return _decode_map_factor(value, type_)
    if isinstance(type_, TensorVectorType):
        obj = _expect_tag(value, "tensor-vector-value", {"left_shape", "right_shape", "entries"})
        left, right = _decode_shape(obj["left_shape"]), _decode_shape(obj["right_shape"])
        if left != _shape_from_type(type_.left) or right != _shape_from_type(type_.right):
            raise SerializationError("tensor-vector runtime factor tree does not match its type")
        entries = obj["entries"]
        if not isinstance(entries, list) or len(entries) != type_.size:
            raise SerializationError("tensor-vector payload has the wrong number of entries")
        return TensorVector(left, right, tuple(_decode_scalar(x, type_.element) for x in entries))
    if isinstance(type_, TensorSpaceMapType):
        obj = _expect_tag(value, "tensor-space-map-value", {"domain_shape", "codomain_shape", "index_map"})
        domain, codomain = _decode_shape(obj["domain_shape"]), _decode_shape(obj["codomain_shape"])
        if domain != _shape_from_type(type_.domain) or codomain != _shape_from_type(type_.codomain):
            raise SerializationError("structural-map factor trees do not match their declared type")
        if not isinstance(obj["index_map"], list):
            raise SerializationError("structural-map permutation must be a list")
        permutation = tuple(_read_int(i, "structural-map index", minimum=0) for i in obj["index_map"])
        try:
            return TensorSpaceMap(domain, codomain, permutation)
        except (TypeError, ValueError) as exc:
            raise SerializationError(f"invalid structural-map permutation: {exc}") from exc
    if isinstance(type_, TensorLinearMapType):
        return _decode_map_factor(value, type_)
    raise SerializationError(f"unsupported value type {type(type_).__name__}")


_TERM_LAYOUT: dict[type, tuple[str, tuple[str, ...]]] = {
    Add: ("add", ("left", "right")),
    Mul: ("mul", ("left", "right")),
    Div: ("div", ("left", "right")),
    Equal: ("equal", ("left", "right")),
    Trace: ("trace", ("matrix",)),
    Conjugate: ("conjugate", ("value",)),
    Adjoint: ("adjoint", ("matrix",)),
    VectorIndex: ("vector-index", ("vector", "index")),
    ApplyLinearMap: ("apply-linear-map", ("linear_map", "vector")),
    ComposeLinearMaps: ("compose-linear-maps", ("outer", "inner")),
    ScaleVector: ("scale-vector", ("vector", "scalar")),
    TensorProductVectors: ("tensor-product-vectors", ("left", "right")),
    TensorProductMaps: ("tensor-product-maps", ("left", "right")),
    ApplyTensorMap: ("apply-tensor-map", ("tensor_map", "vector")),
    ComposeTensorMaps: ("compose-tensor-maps", ("outer", "inner")),
    ApplyTensorSpaceMap: ("apply-tensor-space-map", ("structural_map", "vector")),
    ComposeTensorSpaceMaps: ("compose-tensor-space-maps", ("outer", "inner")),
    ScaleTensorVector: ("scale-tensor-vector", ("vector", "scalar")),
}
_TERM_CLASSES = {tag: (cls, fields) for cls, (tag, fields) in _TERM_LAYOUT.items()}


def _encode_term(term: Any) -> dict[str, Any]:
    if type(term) is Lambda:
        return {
            "tag": "lambda", "parameter": term.parameter,
            "parameter_type": _encode_type(term.parameter_type),
            "body": _encode_term(term.body),
        }
    if type(term) is ApplyFunction:
        return {
            "tag": "apply-function",
            "function": _encode_term(term.function),
            "argument": _encode_term(term.argument),
        }
    if type(term) is Var:
        return {"tag": "var", "name": term.name}
    if type(term) is Let:
        return {"tag": "let", "name": term.name, "value": _encode_term(term.value),
                "body": _encode_term(term.body)}
    if type(term) is Const:
        return {"tag": "const", "type": _encode_type(term.type), "value": _encode_value(term.value, term.type)}
    if type(term) is PowInt:
        return {
            "tag": "pow-int",
            "base": _encode_term(term.base),
            "exponent": _int_text(term.exponent, "integer exponent"),
        }
    layout = _TERM_LAYOUT.get(type(term))
    if layout is None:
        raise SerializationError(f"unsupported term node {type(term).__name__}")
    tag, fields = layout
    return {"tag": tag, **{field: _encode_term(getattr(term, field)) for field in fields}}


def _decode_term(
    value: Any,
    allow_bindings: bool = False,
    allow_functions: bool = False,
    allow_arithmetic: bool = False,
) -> Any:
    if not isinstance(value, dict) or not isinstance(value.get("tag"), str):
        raise SerializationError("term node must be a tagged object")
    tag = value["tag"]
    if tag in ("div", "pow-int") and not allow_arithmetic:
        raise SerializationError(
            f"term tag {tag!r} requires term serialization version {TERM_ARITHMETIC_VERSION}"
        )
    if tag == "pow-int":
        obj = _expect_tag(value, tag, {"base", "exponent"})
        return PowInt(
            _decode_term(obj["base"], allow_bindings, allow_functions, allow_arithmetic),
            _read_int(obj["exponent"], "integer exponent"),
        )
    if tag in ("lambda", "apply-function"):
        if not allow_functions:
            raise SerializationError(f"term tag {tag!r} requires term serialization version 3")
        if tag == "lambda":
            obj = _expect_tag(value, tag, {"parameter", "parameter_type", "body"})
            return Lambda(
                obj["parameter"],
                _decode_type(obj["parameter_type"], allow_functions),
                _decode_term(obj["body"], allow_bindings, allow_functions, allow_arithmetic),
            )
        obj = _expect_tag(value, tag, {"function", "argument"})
        return ApplyFunction(
            _decode_term(obj["function"], allow_bindings, allow_functions, allow_arithmetic),
            _decode_term(obj["argument"], allow_bindings, allow_functions, allow_arithmetic),
        )
    if tag in ("var", "let"):
        if not allow_bindings:
            raise SerializationError(f"term tag {tag!r} requires term serialization version 2")
        if tag == "var":
            obj = _expect_tag(value, tag, {"name"})
            return Var(obj["name"])
        obj = _expect_tag(value, tag, {"name", "value", "body"})
        return Let(obj["name"], _decode_term(obj["value"], allow_bindings, allow_functions, allow_arithmetic),
                   _decode_term(obj["body"], allow_bindings, allow_functions, allow_arithmetic))
    if tag == "const":
        obj = _expect_tag(value, tag, {"type", "value"})
        type_ = _decode_type(obj["type"])
        return Const(_decode_value(obj["value"], type_), type_)
    if tag not in _TERM_CLASSES:
        raise SerializationError(f"unknown term tag {tag!r}")
    cls, fields = _TERM_CLASSES[tag]
    obj = _expect_tag(value, tag, set(fields))
    return cls(**{field: _decode_term(obj[field], allow_bindings, allow_functions, allow_arithmetic) for field in fields})


def _term_features(term: Any) -> tuple[bool, bool, bool]:
    """Return whether a term contains bindings, functions, or scalar extensions."""
    if type(term) is Const:
        return False, False, False
    if type(term) is Var:
        return True, False, False
    if type(term) is Let:
        left, right = _term_features(term.value), _term_features(term.body)
        return True, left[1] or right[1], left[2] or right[2]
    if type(term) is Lambda:
        features = _term_features(term.body)
        return features[0], True, features[2]
    if type(term) is ApplyFunction:
        left, right = _term_features(term.function), _term_features(term.argument)
        return left[0] or right[0], True, left[2] or right[2]
    if type(term) is PowInt:
        features = _term_features(term.base)
        return features[0], features[1], True
    layout = _TERM_LAYOUT.get(type(term))
    if layout is None:
        raise SerializationError(f"unsupported term node {type(term).__name__}")
    _, fields = layout
    features = [_term_features(getattr(term, field)) for field in fields]
    return (
        any(item[0] for item in features),
        any(item[1] for item in features),
        type(term) is Div or any(item[2] for item in features),
    )

def _contains_binding_term(term: Any) -> bool:
    return _term_features(term)[0]


def _contains_function_type(type_: Type) -> bool:
    return isinstance(type_, FunctionType)


def _safe_decode(operation, *args):
    try:
        return operation(*args)
    except SerializationError:
        raise
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise SerializationError(str(exc)) from exc


def dumps_type(type_: Type) -> bytes:
    """Serialize one core type using v1 or the function-type-only v2 extension."""
    version = TYPE_FUNCTION_VERSION if _contains_function_type(type_) else VERSION
    return _document("type", _encode_type(type_), version=version)


def loads_type(data: bytes | str) -> Type:
    """Decode canonical type documents v1/v2 and enforce tag/version agreement."""
    payload, version = _parse_document(
        data, "type", allowed_versions=(VERSION, TYPE_FUNCTION_VERSION), with_version=True
    )
    type_ = _safe_decode(_decode_type, payload, version == TYPE_FUNCTION_VERSION)
    if (version == TYPE_FUNCTION_VERSION) != _contains_function_type(type_):
        raise SerializationError("type serialization version does not match its tags")
    return type_


def dumps_value(value: Any, type_: Type) -> bytes:
    """Serialize a runtime value together with its validating type."""
    return _document("value", {"type": _encode_type(type_), "value": _encode_value(value, type_)})


def loads_value(data: bytes | str) -> tuple[Any, Type]:
    """Decode a typed value, returning the value and its type."""
    payload = _parse_document(data, "value")
    def decode():
        obj = _expect_object(payload, {"type", "value"}, "typed value payload")
        type_ = _decode_type(obj["type"])
        return _decode_value(obj["value"], type_), type_
    return _safe_decode(decode)


def dumps_term(term: Any) -> bytes:
    """Serialize a well-typed closed term with its canonical format version."""
    _safe_decode(infer, term)
    has_bindings, has_functions, has_arithmetic = _term_features(term)
    version = (
        TERM_ARITHMETIC_VERSION if has_arithmetic
        else TERM_FUNCTION_VERSION if has_functions
        else TERM_BINDING_VERSION if has_bindings
        else VERSION
    )
    return _document("term", _encode_term(term), version=version)


def loads_term(data: bytes | str) -> Any:
    """Decode v1-v4 terms and enforce tag/version agreement."""
    payload, version = _parse_document(
        data, "term",
        allowed_versions=(VERSION, TERM_BINDING_VERSION, TERM_FUNCTION_VERSION, TERM_ARITHMETIC_VERSION),
        with_version=True,
    )
    term = _safe_decode(
        _decode_term, payload,
        version >= TERM_BINDING_VERSION,
        version >= TERM_FUNCTION_VERSION,
        version >= TERM_ARITHMETIC_VERSION,
    )
    has_bindings, has_functions, has_arithmetic = _term_features(term)
    expected_version = (
        TERM_ARITHMETIC_VERSION if has_arithmetic
        else TERM_FUNCTION_VERSION if has_functions
        else TERM_BINDING_VERSION if has_bindings
        else VERSION
    )
    if expected_version != version:
        raise SerializationError("term serialization version does not match its node tags")
    _safe_decode(infer, term)
    return term
