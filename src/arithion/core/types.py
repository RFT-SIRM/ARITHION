"""Types of the initial Arithion core."""

from __future__ import annotations

from dataclasses import dataclass


class Type:
    """Marker base class for core types."""


@dataclass(frozen=True)
class BoolType(Type):
    pass


@dataclass(frozen=True)
class RatType(Type):
    """The field of exact rational numbers Q."""


@dataclass(frozen=True)
class GaussianRatType(Type):
    """The exact field Q(i) of Gaussian rationals."""

@dataclass(frozen=True)
class FunctionType(Type):
    """A first-class pure function type from domain to codomain."""

    domain: Type
    codomain: Type

    def __post_init__(self) -> None:
        if not isinstance(self.domain, Type) or not isinstance(self.codomain, Type):
            raise TypeError("function domain and codomain must be Arithion types")



def _require_positive_dimension(value: int, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{label} must be an integer")
    if value <= 0:
        raise ValueError(f"{label} must be positive")


@dataclass(frozen=True)
class FiniteIndexType(Type):
    """The finite index type Fin(size) = {0, ..., size - 1}."""

    size: int

    def __post_init__(self) -> None:
        _require_positive_dimension(self.size, "finite index cardinality")


@dataclass(frozen=True)
class VectorType(Type):
    """Vectors of a fixed positive dimension over one exact scalar domain."""

    size: int
    element: Type

    def __post_init__(self) -> None:
        _require_positive_dimension(self.size, "vector dimension")
        if not isinstance(self.element, (RatType, GaussianRatType)):
            raise TypeError("vector elements must currently be exact scalar types")


@dataclass(frozen=True)
class MatrixType(Type):
    rows: int
    cols: int
    element: Type

    def __post_init__(self) -> None:
        _require_positive_dimension(self.rows, "matrix row count")
        _require_positive_dimension(self.cols, "matrix column count")
        if not isinstance(self.element, (RatType, GaussianRatType)):
            raise TypeError("matrix elements must currently be exact scalar types")


@dataclass(frozen=True)
class LinearMapType(Type):
    """A linear map from one finite vector type to another over the same field."""

    domain: VectorType
    codomain: VectorType

    def __post_init__(self) -> None:
        if not isinstance(self.domain, VectorType) or not isinstance(self.codomain, VectorType):
            raise TypeError("linear-map domain and codomain must be VectorType values")
        if self.domain.element != self.codomain.element:
            raise TypeError("linear maps must preserve their scalar field")

    @property
    def element(self) -> Type:
        return self.domain.element


@dataclass(frozen=True)
class TensorUnitType(Type):
    """The distinguished tensor unit object over an exact scalar field."""

    element: Type

    def __post_init__(self) -> None:
        if not isinstance(self.element, (RatType, GaussianRatType)):
            raise TypeError("tensor-unit scalar domain must be Rat or GaussianRat")

    @property
    def size(self) -> int:
        return 1


@dataclass(frozen=True)
class TensorVectorType(Type):
    """A recursively parenthesized tensor product, retaining every factor."""

    left: VectorType | TensorVectorType | TensorUnitType
    right: VectorType | TensorVectorType | TensorUnitType

    def __post_init__(self) -> None:
        valid = (VectorType, TensorVectorType, TensorUnitType)
        if not isinstance(self.left, valid) or not isinstance(self.right, valid):
            raise TypeError("tensor factors must be vector, tensor-vector, or tensor-unit types")
        if self.left.element != self.right.element:
            raise TypeError("tensor-vector factors must use the same scalar field")

    @property
    def size(self) -> int:
        return self.left.size * self.right.size

    @property
    def element(self) -> Type:
        return self.left.element


TensorSpaceType = VectorType | TensorVectorType | TensorUnitType


@dataclass(frozen=True)
class TensorSpaceMapType(Type):
    """A structural isomorphism between recursively factored tensor-space objects."""

    domain: TensorSpaceType
    codomain: TensorSpaceType

    def __post_init__(self) -> None:
        valid = (VectorType, TensorVectorType, TensorUnitType)
        if not isinstance(self.domain, valid) or not isinstance(self.codomain, valid):
            raise TypeError("structural map endpoints must be tensor-space types")
        if self.domain.size != self.codomain.size:
            raise TypeError("structural tensor maps must preserve total dimension")
        if self.domain.element != self.codomain.element:
            raise TypeError("structural tensor maps must preserve the scalar field")


@dataclass(frozen=True)
class TensorLinearMapType(Type):
    """A recursive tensor product of linear maps, preserving both map trees."""

    left: LinearMapType | TensorLinearMapType
    right: LinearMapType | TensorLinearMapType

    def __post_init__(self) -> None:
        valid = (LinearMapType, TensorLinearMapType)
        if not isinstance(self.left, valid) or not isinstance(self.right, valid):
            raise TypeError("tensor-map factors must be linear-map or tensor-map types")
        if self.left.element != self.right.element:
            raise TypeError("tensor-map factors must use the same scalar field")

    @property
    def element(self) -> Type:
        return self.left.element

    @property
    def domain(self) -> TensorVectorType:
        return TensorVectorType(self.left.domain, self.right.domain)

    @property
    def codomain(self) -> TensorVectorType:
        return TensorVectorType(self.left.codomain, self.right.codomain)


BOOL = BoolType()
RAT = RatType()
GAUSSIAN_RAT = GaussianRatType()


def is_numeric_type(value: Type) -> bool:
    return isinstance(value, (RatType, GaussianRatType))
