"""Finite tensor products with factor-preserving runtime values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.vector import Vector

T = TypeVar("T")


def _positive_dimension(value: int, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{label} must be an integer")
    if value <= 0:
        raise ValueError(f"{label} must be positive")


def _pair_index(left_index: int, right_index: int, right_dimension: int,
                left_dimension: int) -> int:
    if isinstance(left_index, bool) or not isinstance(left_index, int):
        raise TypeError("left tensor index must be an integer")
    if isinstance(right_index, bool) or not isinstance(right_index, int):
        raise TypeError("right tensor index must be an integer")
    if not 0 <= left_index < left_dimension:
        raise IndexError(f"left tensor index {left_index} is out of range")
    if not 0 <= right_index < right_dimension:
        raise IndexError(f"right tensor index {right_index} is out of range")
    return left_index * right_dimension + right_index


@dataclass(frozen=True)
class TensorVector(Generic[T]):
    """Coordinates on V ⊗ W, retaining the dimensions of both factors.

    The basis is left-major lexicographic: (i,j) -> i * dim(W) + j.
    The entries may describe an arbitrary tensor, not only a simple tensor.
    """

    left_dimension: int
    right_dimension: int
    entries: tuple[T, ...]

    def __init__(
        self,
        left_dimension: int,
        right_dimension: int,
        entries: tuple[T, ...] | list[T],
    ) -> None:
        _positive_dimension(left_dimension, "left tensor factor dimension")
        _positive_dimension(right_dimension, "right tensor factor dimension")
        canonical = tuple(entries)
        expected = left_dimension * right_dimension
        if len(canonical) != expected:
            raise ValueError(
                f"tensor vector requires {expected} entries, received {len(canonical)}"
            )
        scalar_type = type(canonical[0])
        if any(type(value) is not scalar_type for value in canonical):
            raise TypeError("all tensor-vector entries must belong to the same scalar type")
        object.__setattr__(self, "left_dimension", left_dimension)
        object.__setattr__(self, "right_dimension", right_dimension)
        object.__setattr__(self, "entries", canonical)

    @property
    def dimension(self) -> int:
        return self.left_dimension * self.right_dimension

    def flat_index(self, left_index: int, right_index: int) -> int:
        return _pair_index(
            left_index,
            right_index,
            self.right_dimension,
            self.left_dimension,
        )

    def coordinate(self, left_index: int, right_index: int) -> T:
        return self.entries[self.flat_index(left_index, right_index)]

    @classmethod
    def from_factors(cls, left: Vector[T], right: Vector[T]) -> "TensorVector[T]":
        if not isinstance(left, Vector) or not isinstance(right, Vector):
            raise TypeError("tensor vector factors must both be Vector values")
        if type(left.entries[0]) is not type(right.entries[0]):
            raise TypeError("tensor factors must use the same scalar field")
        return cls(
            left.dimension,
            right.dimension,
            tuple(a * b for a in left.entries for b in right.entries),
        )

    def __add__(self, other: "TensorVector[T]") -> "TensorVector[T]":
        if not isinstance(other, TensorVector):
            return NotImplemented
        if (
            self.left_dimension != other.left_dimension
            or self.right_dimension != other.right_dimension
        ):
            raise ValueError("tensor-vector factors do not match for addition")
        if type(self.entries[0]) is not type(other.entries[0]):
            raise TypeError("tensor-vector addition requires the same scalar field")
        return TensorVector(
            self.left_dimension,
            self.right_dimension,
            tuple(a + b for a, b in zip(self.entries, other.entries)),
        )

    def scale(self, scalar: T) -> "TensorVector[T]":
        if type(scalar) is not type(self.entries[0]):
            raise TypeError("tensor-vector scaling requires its scalar field")
        return TensorVector(
            self.left_dimension,
            self.right_dimension,
            tuple(value * scalar for value in self.entries),
        )


@dataclass(frozen=True)
class TensorLinearMap(Generic[T]):
    """The tensor product A ⊗ B, retaining both factor maps."""

    left: LinearMap[T]
    right: LinearMap[T]

    def __post_init__(self) -> None:
        if not isinstance(self.left, LinearMap) or not isinstance(self.right, LinearMap):
            raise TypeError("tensor-map factors must both be LinearMap values")
        if self.left.scalar_type is not self.right.scalar_type:
            raise TypeError("tensor-map factors must use the same scalar field")

    @property
    def scalar_type(self) -> type:
        return self.left.scalar_type

    @property
    def domain_left_dimension(self) -> int:
        return self.left.domain_dimension

    @property
    def domain_right_dimension(self) -> int:
        return self.right.domain_dimension

    @property
    def codomain_left_dimension(self) -> int:
        return self.left.codomain_dimension

    @property
    def codomain_right_dimension(self) -> int:
        return self.right.codomain_dimension

    @property
    def matrix(self) -> Matrix[T]:
        """Kronecker matrix in the same left-major basis order as TensorVector."""
        return self.left.matrix.kronecker(self.right.matrix)

    def compose(self, other: "TensorLinearMap[T]") -> "TensorLinearMap[T]":
        """Return self ∘ other factorwise.

        (A ⊗ B) ∘ (C ⊗ D) = (A ∘ C) ⊗ (B ∘ D)
        whenever both component compositions are well-typed.
        """
        if not isinstance(other, TensorLinearMap):
            raise TypeError("tensor maps can only be composed with tensor maps")
        return TensorLinearMap(
            self.left.compose(other.left),
            self.right.compose(other.right),
        )

    @classmethod
    def identity(
        cls,
        left_dimension: int,
        right_dimension: int,
        one: T,
    ) -> "TensorLinearMap[T]":
        """Identity on V ⊗ W, represented by I_V ⊗ I_W."""
        return cls(
            LinearMap.identity(left_dimension, one),
            LinearMap.identity(right_dimension, one),
        )

    def apply(self, vector: TensorVector[T]) -> TensorVector[T]:
        if not isinstance(vector, TensorVector):
            raise TypeError("tensor maps act on TensorVector values")
        if (
            vector.left_dimension != self.domain_left_dimension
            or vector.right_dimension != self.domain_right_dimension
        ):
            raise ValueError(
                "tensor-map domain factors "
                f"({self.domain_left_dimension}, {self.domain_right_dimension}) "
                "do not match tensor-vector factors "
                f"({vector.left_dimension}, {vector.right_dimension})"
            )
        if type(vector.entries[0]) is not self.scalar_type:
            raise TypeError("tensor-map argument must use the map's scalar field")

        column = Matrix(tuple((value,) for value in vector.entries))
        output = self.matrix @ column
        return TensorVector(
            self.codomain_left_dimension,
            self.codomain_right_dimension,
            tuple(row[0] for row in output.data),
        )
