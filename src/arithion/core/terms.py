"""Typed expression nodes and constructors for the Arithion core."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from arithion.core.types import Type
from arithion.domains.gaussian import GaussianRational
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import TensorLinearMap, TensorVector
from arithion.domains.vector import FiniteIndex, Vector


@dataclass(frozen=True)
class Const:
    value: Any
    type: Type


@dataclass(frozen=True)
class Add:
    left: "Term"
    right: "Term"


@dataclass(frozen=True)
class Mul:
    left: "Term"
    right: "Term"


@dataclass(frozen=True)
class Equal:
    left: "Term"
    right: "Term"


@dataclass(frozen=True)
class Trace:
    matrix: "Term"


@dataclass(frozen=True)
class Conjugate:
    value: "Term"


@dataclass(frozen=True)
class Adjoint:
    """Conjugate transpose of a matrix expression."""

    matrix: "Term"


@dataclass(frozen=True)
class VectorIndex:
    """Select one vector entry with an index from the matching Fin(n)."""

    vector: "Term"
    index: "Term"


@dataclass(frozen=True)
class ApplyLinearMap:
    """Apply a finite-dimensional linear map to a vector."""

    linear_map: "Term"
    vector: "Term"


@dataclass(frozen=True)
class ComposeLinearMaps:
    """Compose outer after inner, matching matrix multiplication A @ B."""

    outer: "Term"
    inner: "Term"


@dataclass(frozen=True)
class ScaleVector:
    """Multiply each entry of a vector by one scalar from its base field."""

    vector: "Term"
    scalar: "Term"


@dataclass(frozen=True)
class TensorProductVectors:
    """Construct the simple tensor v ⊗ w with left-major basis ordering."""

    left: "Term"
    right: "Term"


@dataclass(frozen=True)
class TensorProductMaps:
    """Construct A ⊗ B using the matching Kronecker-product convention."""

    left: "Term"
    right: "Term"


@dataclass(frozen=True)
class ApplyTensorMap:
    """Apply a factor-preserving tensor linear map to a tensor vector."""

    tensor_map: "Term"
    vector: "Term"


@dataclass(frozen=True)
class ScaleTensorVector:
    """Multiply a tensor vector by a scalar from its common base field."""

    vector: "Term"
    scalar: "Term"


@dataclass(frozen=True)
class ComposeTensorMaps:
    """Compose outer and inner tensor maps, preserving both factors."""

    outer: "Term"
    inner: "Term"


Term = (
    Const | Add | Mul | Equal | Trace | Conjugate | Adjoint
    | VectorIndex | ApplyLinearMap | ComposeLinearMaps | ScaleVector
    | TensorProductVectors | TensorProductMaps | ApplyTensorMap | ComposeTensorMaps | ScaleTensorVector
)


def rational(value: int | Fraction) -> Const:
    from arithion.core.types import RAT

    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise TypeError("rational constants require an int or Fraction; floats are not accepted")
    return Const(Fraction(value), RAT)


def gaussian(value: GaussianRational) -> Const:
    from arithion.core.types import GAUSSIAN_RAT

    if not isinstance(value, GaussianRational):
        raise TypeError("gaussian constants require a GaussianRational value")
    return Const(value, GAUSSIAN_RAT)


def finite_index(value: FiniteIndex) -> Const:
    from arithion.core.types import FiniteIndexType

    if not isinstance(value, FiniteIndex):
        raise TypeError("finite_index expects a FiniteIndex value")
    return Const(value, FiniteIndexType(value.size))


def vector(value: Vector, element_type: Type) -> Const:
    from arithion.core.types import VectorType

    if not isinstance(value, Vector):
        raise TypeError("vector expects a Vector value")
    return Const(value, VectorType(value.dimension, element_type))


def linear_map(value: LinearMap, element_type: Type) -> Const:
    from arithion.core.types import LinearMapType, VectorType

    if not isinstance(value, LinearMap):
        raise TypeError("linear_map expects a LinearMap value")
    return Const(
        value,
        LinearMapType(
            domain=VectorType(value.domain_dimension, element_type),
            codomain=VectorType(value.codomain_dimension, element_type),
        ),
    )


def tensor_vector(value: TensorVector, left_type: VectorType, right_type: VectorType) -> Const:
    from arithion.core.types import TensorVectorType

    if not isinstance(value, TensorVector):
        raise TypeError("tensor_vector expects a TensorVector value")
    return Const(value, TensorVectorType(left_type, right_type))


def tensor_linear_map(
    value: TensorLinearMap,
    left_type: LinearMapType,
    right_type: LinearMapType,
) -> Const:
    from arithion.core.types import TensorLinearMapType

    if not isinstance(value, TensorLinearMap):
        raise TypeError("tensor_linear_map expects a TensorLinearMap value")
    return Const(value, TensorLinearMapType(left_type, right_type))


def matrix(value: Matrix, element_type: Type) -> Const:
    from arithion.core.types import MatrixType

    if not isinstance(value, Matrix):
        raise TypeError("matrix expects a Matrix value")
    rows, cols = value.shape
    return Const(value, MatrixType(rows, cols, element_type))
