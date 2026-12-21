"""Finite-dimensional linear maps represented by exact matrices."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from arithion.domains.matrix import Matrix
from arithion.domains.vector import Vector

T = TypeVar("T")


@dataclass(frozen=True)
class LinearMap(Generic[T]):
    """A linear map whose matrix columns are domain basis images."""

    matrix: Matrix[T]

    def __post_init__(self) -> None:
        if not isinstance(self.matrix, Matrix):
            raise TypeError("a linear map must be represented by a Matrix")
        scalar_type = type(self.matrix.data[0][0])
        if any(
            type(value) is not scalar_type
            for row in self.matrix.data for value in row
        ):
            raise TypeError("all linear-map coefficients must belong to one scalar field")

    @property
    def scalar_type(self) -> type:
        return type(self.matrix.data[0][0])

    @property
    def domain_dimension(self) -> int:
        return self.matrix.shape[1]

    @property
    def codomain_dimension(self) -> int:
        return self.matrix.shape[0]

    def apply(self, vector: Vector[T]) -> Vector[T]:
        if not isinstance(vector, Vector):
            raise TypeError("linear maps act on Vector values")
        if vector.dimension != self.domain_dimension:
            raise ValueError(
                f"map domain has dimension {self.domain_dimension}, "
                f"received vector dimension {vector.dimension}"
            )
        if type(vector.entries[0]) is not self.scalar_type:
            raise TypeError("linear-map argument must use the map's scalar field")

        output: list[T] = []
        for row in self.matrix.data:
            total = row[0] * 0
            for coefficient, value in zip(row, vector.entries):
                total = total + coefficient * value
            output.append(total)
        return Vector(tuple(output))

    def compose(self, other: "LinearMap[T]") -> "LinearMap[T]":
        """Return self ∘ other; matrix(self ∘ other) is A @ B."""
        if not isinstance(other, LinearMap):
            raise TypeError("linear maps can only be composed with linear maps")
        if other.codomain_dimension != self.domain_dimension:
            raise ValueError(
                "linear-map composition mismatch: inner map codomain "
                f"{other.codomain_dimension}, outer map domain {self.domain_dimension}"
            )
        if other.scalar_type is not self.scalar_type:
            raise TypeError("linear-map composition requires the same scalar field")
        return LinearMap(self.matrix @ other.matrix)

    @classmethod
    def identity(cls, dimension: int, one: T) -> "LinearMap[T]":
        return cls(Matrix.identity(dimension, one))
