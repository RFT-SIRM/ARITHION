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


@dataclass(frozen=True)
class TensorVectorType(Type):
    """The tensor product V ⊗ W, retaining both vector-space factors."""

    left: VectorType
    right: VectorType

    def __post_init__(self) -> None:
        if not isinstance(self.left, VectorType) or not isinstance(self.right, VectorType):
            raise TypeError("tensor-vector factors must be VectorType values")
        if self.left.element != self.right.element:
            raise TypeError("tensor-vector factors must use the same scalar field")

    @property
    def size(self) -> int:
        return self.left.size * self.right.size

    @property
    def element(self) -> Type:
        return self.left.element


@dataclass(frozen=True)
class TensorLinearMapType(Type):
    """A ⊗ B, preserving the two map factors and their domain/codomain factors."""

    left: LinearMapType
    right: LinearMapType

    def __post_init__(self) -> None:
        if not isinstance(self.left, LinearMapType) or not isinstance(self.right, LinearMapType):
            raise TypeError("tensor-map factors must be LinearMapType values")
        if self.left.domain.element != self.right.domain.element:
            raise TypeError("tensor-map factors must use the same scalar field")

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
