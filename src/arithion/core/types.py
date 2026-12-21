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
class MatrixType(Type):
    rows: int
    cols: int
    element: Type

    def __post_init__(self) -> None:
        if self.rows <= 0 or self.cols <= 0:
            raise ValueError("matrix dimensions must be positive")
        if not isinstance(self.element, (RatType, GaussianRatType)):
            raise TypeError("matrix elements must currently be exact scalar types")

BOOL = BoolType()
RAT = RatType()
GAUSSIAN_RAT = GaussianRatType()

def is_numeric_type(value: Type) -> bool:
    return isinstance(value, (RatType, GaussianRatType))
