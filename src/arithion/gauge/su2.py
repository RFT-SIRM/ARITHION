"""Exact SU(2) elements represented by Gaussian-rational 2x2 matrices."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from arithion.domains.gaussian import GaussianRational
from arithion.domains.matrix import Matrix


@dataclass(frozen=True)
class SU2Element:
    matrix: Matrix[GaussianRational]

    def __post_init__(self) -> None:
        if not isinstance(self.matrix, Matrix) or self.matrix.shape != (2, 2):
            raise TypeError("an SU(2) element must be represented by a 2x2 Matrix")
        if any(type(value) is not GaussianRational
               for row in self.matrix.data for value in row):
            raise TypeError("SU(2) matrix entries must be exact Gaussian rationals")
        identity = Matrix.identity(2, GaussianRational(1))
        if self.matrix.conjugate_transpose() @ self.matrix != identity:
            raise ValueError("SU(2) matrix must be exactly unitary")
        if self.matrix.determinant_2x2() != GaussianRational(1):
            raise ValueError("SU(2) matrix must have determinant exactly one")

    @classmethod
    def from_parameters(cls, a: GaussianRational, b: GaussianRational) -> SU2Element:
        if not isinstance(a, GaussianRational) or not isinstance(b, GaussianRational):
            raise TypeError("SU(2) parameters must be GaussianRational values")
        if a.norm_squared() + b.norm_squared() != Fraction(1):
            raise ValueError("SU(2) parameters must satisfy |a|^2 + |b|^2 = 1")
        return cls(Matrix(((a, b), (-b.conjugate(), a.conjugate()))))

    @classmethod
    def identity(cls) -> SU2Element:
        return cls(Matrix.identity(2, GaussianRational(1)))

    def __matmul__(self, other: SU2Element) -> SU2Element:
        if not isinstance(other, SU2Element):
            return NotImplemented
        return SU2Element(self.matrix @ other.matrix)

    def inverse(self) -> SU2Element:
        return SU2Element(self.matrix.conjugate_transpose())

    def is_identity(self) -> bool:
        return self.matrix == Matrix.identity(2, GaussianRational(1))
