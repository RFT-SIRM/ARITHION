"""Typed expression nodes and constructors for the Arithion core."""

from __future__ import annotations

from dataclasses import dataclass, fields
from fractions import Fraction
from typing import Any

from arithion.core.names import validate_identifier
from arithion.core.types import (
    Type, FunctionType, LinearMapType, TensorLinearMapType, TensorVectorType,
    TensorUnitType, TensorSpaceType, VectorType, RatType, GaussianRatType,
)
from arithion.domains.gaussian import GaussianRational
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import (
    TensorLinearMap, TensorSpaceMap, TensorShape, TensorUnitShape,
    TensorUnitValue, TensorVector, UNIT_SHAPE,
)
from arithion.domains.vector import FiniteIndex, Vector


@dataclass(frozen=True)
class Const:
    value: Any
    type: Type


@dataclass(frozen=True)
class Var:
    """A variable resolved in the current lexical context."""
    name: str
    def __post_init__(self) -> None:
        validate_identifier(self.name)


@dataclass(frozen=True)
class Let:
    """A non-recursive local binding; value is outside the new binding's scope."""
    name: str
    value: "Term"
    body: "Term"
    def __post_init__(self) -> None:
        validate_identifier(self.name)


@dataclass(frozen=True)
class Lambda:
    """A non-recursive function abstraction with an explicit parameter type."""

    parameter: str
    parameter_type: Type
    body: "Term"

    def __post_init__(self) -> None:
        validate_identifier(self.parameter)
        if not isinstance(self.parameter_type, Type):
            raise TypeError("lambda parameter_type must be an Arithion Type")


@dataclass(frozen=True)
class ApplyFunction:
    """Call a first-class function with one argument."""

    function: "Term"
    argument: "Term"


@dataclass(frozen=True)
class Add:
    left: "Term"
    right: "Term"


MAX_INTEGER_POWER_ABS = 64


@dataclass(frozen=True)
class Mul:
    left: "Term"
    right: "Term"


@dataclass(frozen=True)
class Div:
    """Exact scalar division over Q or Q(i)."""

    left: "Term"
    right: "Term"


@dataclass(frozen=True)
class PowInt:
    """Raise an exact Q or Q(i) scalar to a bounded integer exponent."""

    base: "Term"
    exponent: int

    def __post_init__(self) -> None:
        if type(self.exponent) is not int:
            raise TypeError("integer exponent must be an int; bool and floats are not accepted")
        if abs(self.exponent) > MAX_INTEGER_POWER_ABS:
            raise ValueError(
                f"integer exponent magnitude exceeds {MAX_INTEGER_POWER_ABS}"
            )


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
class ApplyTensorSpaceMap:
    """Apply an associator, symmetry, or other structural tensor isomorphism."""

    structural_map: "Term"
    vector: "Term"


@dataclass(frozen=True)
class ComposeTensorSpaceMaps:
    """Compose structural tensor isomorphisms, outer after inner."""

    outer: "Term"
    inner: "Term"


@dataclass(frozen=True)
class ComposeTensorMaps:
    """Compose outer and inner tensor maps, preserving both factors."""

    outer: "Term"
    inner: "Term"


Term = (
    Const | Var | Let | Lambda | ApplyFunction | Add | Mul | Div | PowInt | Equal | Trace | Conjugate | Adjoint
    | VectorIndex | ApplyLinearMap | ComposeLinearMaps | ScaleVector
    | TensorProductVectors | TensorProductMaps | ApplyTensorMap | ComposeTensorMaps | ScaleTensorVector
    | ApplyTensorSpaceMap | ComposeTensorSpaceMaps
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


def tensor_vector(
    value: TensorVector,
    left_type: TensorSpaceType,
    right_type: TensorSpaceType,
) -> Const:
    from arithion.core.types import TensorVectorType

    if not isinstance(value, TensorVector):
        raise TypeError("tensor_vector expects a TensorVector value")
    return Const(value, TensorVectorType(left_type, right_type))


def tensor_linear_map(
    value: TensorLinearMap,
    left_type: LinearMapType | TensorLinearMapType,
    right_type: LinearMapType | TensorLinearMapType,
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

def _shape_from_vector_type(type_: TensorSpaceType) -> int | TensorShape | TensorUnitShape:
    if isinstance(type_, TensorUnitType):
        return UNIT_SHAPE
    if isinstance(type_, VectorType):
        return type_.size
    if isinstance(type_, TensorVectorType):
        return TensorShape(
            _shape_from_vector_type(type_.left),
            _shape_from_vector_type(type_.right),
        )
    raise TypeError("tensor factor types must be VectorType or TensorVectorType")


def structural_tensor_map(
    value: TensorSpaceMap,
    domain_type: TensorSpaceType,
    codomain_type: TensorSpaceType,
) -> Const:
    from arithion.core.types import TensorSpaceMapType

    if not isinstance(value, TensorSpaceMap):
        raise TypeError("structural_tensor_map expects a TensorSpaceMap value")
    if value.domain_shape != _shape_from_vector_type(domain_type):
        raise TypeError("structural tensor-map domain does not match its declared type")
    if value.codomain_shape != _shape_from_vector_type(codomain_type):
        raise TypeError("structural tensor-map codomain does not match its declared type")
    return Const(value, TensorSpaceMapType(domain_type, codomain_type))


def tensor_unit(element_type: Type) -> Const:
    """Construct the distinguished tensor unit with its canonical scalar 1."""
    if isinstance(element_type, RatType):
        one = Fraction(1)
    elif isinstance(element_type, GaussianRatType):
        one = GaussianRational(1)
    else:
        raise TypeError("tensor unit requires an exact scalar field")
    return Const(TensorUnitValue(one), TensorUnitType(element_type))


def tensor_left_unitor(value_type: TensorSpaceType) -> Const:
    """lambda_V : I tensor V -> V."""
    from arithion.core.types import TensorSpaceMapType, TensorVectorType as TensorType

    if isinstance(value_type, TensorUnitType):
        domain = TensorType(value_type, value_type)
        codomain = value_type
    else:
        domain = TensorType(TensorUnitType(value_type.element), value_type)
        codomain = value_type
    value = TensorSpaceMap.left_unitor(_shape_from_vector_type(value_type))
    return Const(value, TensorSpaceMapType(domain, codomain))


def tensor_right_unitor(value_type: TensorSpaceType) -> Const:
    """rho_V : V tensor I -> V."""
    from arithion.core.types import TensorSpaceMapType, TensorVectorType as TensorType

    if isinstance(value_type, TensorUnitType):
        domain = TensorType(value_type, value_type)
        codomain = value_type
    else:
        domain = TensorType(value_type, TensorUnitType(value_type.element))
        codomain = value_type
    value = TensorSpaceMap.right_unitor(_shape_from_vector_type(value_type))
    return Const(value, TensorSpaceMapType(domain, codomain))


def tensor_associator(
    left: TensorSpaceType,
    middle: TensorSpaceType,
    right: TensorSpaceType,
) -> Const:
    from arithion.core.types import TensorSpaceMapType, TensorVectorType as TensorType

    domain = TensorType(TensorType(left, middle), right)
    codomain = TensorType(left, TensorType(middle, right))
    value = TensorSpaceMap.associator(
        _shape_from_vector_type(left),
        _shape_from_vector_type(middle),
        _shape_from_vector_type(right),
    )
    return Const(value, TensorSpaceMapType(domain, codomain))


def tensor_swap(
    left: TensorSpaceType,
    right: TensorSpaceType,
) -> Const:
    from arithion.core.types import TensorSpaceMapType, TensorVectorType as TensorType

    domain = TensorType(left, right)
    codomain = TensorType(right, left)
    value = TensorSpaceMap.swap(
        _shape_from_vector_type(left),
        _shape_from_vector_type(right),
    )
    return Const(value, TensorSpaceMapType(domain, codomain))




def free_variables(term: Term) -> frozenset[str]:
    """Return the lexically free identifiers of a term."""
    if type(term) is Const:
        return frozenset()
    if type(term) is PowInt:
        return free_variables(term.base)
    if type(term) is Var:
        return frozenset((term.name,))
    if type(term) is Let:
        return free_variables(term.value) | (free_variables(term.body) - {term.name})
    if type(term) is Lambda:
        return free_variables(term.body) - {term.parameter}
    if type(term) is ApplyFunction:
        return free_variables(term.function) | free_variables(term.argument)
    if type(term).__module__ != __name__:
        raise TypeError(f"unknown term node: {type(term).__name__}")
    result: set[str] = set()
    for descriptor in fields(term):
        result.update(free_variables(getattr(term, descriptor.name)))
    return frozenset(result)
