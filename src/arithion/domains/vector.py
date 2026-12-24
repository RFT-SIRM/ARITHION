"""Finite exact vectors and canonical finite indices."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


def _positive_size(size: int, what: str) -> None:
    if isinstance(size, bool) or not isinstance(size, int):
        raise TypeError(f"{what} must be an integer")
    if size <= 0:
        raise ValueError(f"{what} must be positive")


@dataclass(frozen=True, order=True)
class FiniteIndex:
    """An element of Fin(size), represented by a zero-based integer."""

    value: int
    size: int

    def __post_init__(self) -> None:
        _positive_size(self.size, "finite index cardinality")
        if isinstance(self.value, bool) or not isinstance(self.value, int):
            raise TypeError("finite index value must be an integer")
        if not 0 <= self.value < self.size:
            raise ValueError(f"finite index {self.value} is outside Fin({self.size})")


@dataclass(frozen=True)
class Vector(Generic[T]):
    """A non-empty immutable vector over one concrete scalar type."""

    entries: tuple[T, ...]

    def __init__(self, entries: tuple[T, ...] | list[T]) -> None:
        canonical = tuple(entries)
        if not canonical:
            raise ValueError("vectors must have positive dimension")
        scalar_type = type(canonical[0])
        if any(type(value) is not scalar_type for value in canonical):
            raise TypeError("all vector entries must belong to the same scalar type")
        object.__setattr__(self, "entries", canonical)

    @property
    def dimension(self) -> int:
        return len(self.entries)

    def __len__(self) -> int:
        return self.dimension

    def __iter__(self):
        return iter(self.entries)

    def __getitem__(self, index: FiniteIndex | int) -> T:
        if isinstance(index, FiniteIndex):
            if index.size != self.dimension:
                raise IndexError(
                    f"index belongs to Fin({index.size}), not Fin({self.dimension})"
                )
            return self.entries[index.value]
        if isinstance(index, bool) or not isinstance(index, int):
            raise TypeError("vector indices must be integers or FiniteIndex values")
        if not 0 <= index < self.dimension:
            raise IndexError(f"vector index {index} is outside [0, {self.dimension})")
        return self.entries[index]

    def __add__(self, other: "Vector[T]") -> "Vector[T]":
        if not isinstance(other, Vector):
            return NotImplemented
        if self.dimension != other.dimension:
            raise ValueError(
                f"cannot add vector dimensions {self.dimension} and {other.dimension}"
            )
        if type(self.entries[0]) is not type(other.entries[0]):
            raise TypeError("vector addition requires the same scalar type")
        return Vector(tuple(a + b for a, b in zip(self.entries, other.entries)))

    def __neg__(self) -> "Vector[T]":
        return Vector(tuple(-value for value in self.entries))

    def __sub__(self, other: "Vector[T]") -> "Vector[T]":
        if not isinstance(other, Vector):
            return NotImplemented
        return self + (-other)

    def scale(self, scalar: T) -> "Vector[T]":
        if type(scalar) is not type(self.entries[0]):
            raise TypeError("vector scaling requires a scalar from the vector's field")
        return Vector(tuple(value * scalar for value in self.entries))
