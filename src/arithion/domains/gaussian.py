"""Exact Gaussian rational arithmetic over Q(i)."""

from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from typing import Union

_RationalLike = Union[int, Fraction]

@dataclass(frozen=True)
class GaussianRational:
    real: Fraction = Fraction(0)
    imag: Fraction = Fraction(0)

    def __init__(self, real: _RationalLike = 0, imag: _RationalLike = 0) -> None:
        for component in (real, imag):
            if isinstance(component, bool) or not isinstance(component, (int, Fraction)):
                raise TypeError("Gaussian-rational components require int or Fraction; floats are not accepted")
        object.__setattr__(self, "real", Fraction(real))
        object.__setattr__(self, "imag", Fraction(imag))

    @staticmethod
    def coerce(value: "GaussianRational | _RationalLike") -> "GaussianRational":
        if isinstance(value, GaussianRational):
            return value
        if isinstance(value, (int, Fraction)) and not isinstance(value, bool):
            return GaussianRational(value)
        return NotImplemented

    def __add__(self, other: "GaussianRational | _RationalLike") -> "GaussianRational":
        rhs = self.coerce(other)
        if rhs is NotImplemented:
            return NotImplemented
        return GaussianRational(self.real + rhs.real, self.imag + rhs.imag)
    __radd__ = __add__

    def __sub__(self, other: "GaussianRational | _RationalLike") -> "GaussianRational":
        rhs = self.coerce(other)
        if rhs is NotImplemented:
            return NotImplemented
        return GaussianRational(self.real - rhs.real, self.imag - rhs.imag)

    def __rsub__(self, other: "GaussianRational | _RationalLike") -> "GaussianRational":
        lhs = self.coerce(other)
        if lhs is NotImplemented:
            return NotImplemented
        return lhs - self

    def __mul__(self, other: "GaussianRational | _RationalLike") -> "GaussianRational":
        rhs = self.coerce(other)
        if rhs is NotImplemented:
            return NotImplemented
        return GaussianRational(self.real * rhs.real - self.imag * rhs.imag,
                                self.real * rhs.imag + self.imag * rhs.real)
    __rmul__ = __mul__

    def __truediv__(self, other: "GaussianRational | _RationalLike") -> "GaussianRational":
        rhs = self.coerce(other)
        if rhs is NotImplemented:
            return NotImplemented
        denominator = rhs.real * rhs.real + rhs.imag * rhs.imag
        if denominator == 0:
            raise ZeroDivisionError("division by zero in Q(i)")
        numerator = self * rhs.conjugate()
        return GaussianRational(numerator.real / denominator, numerator.imag / denominator)

    def __neg__(self) -> "GaussianRational":
        return GaussianRational(-self.real, -self.imag)

    def conjugate(self) -> "GaussianRational":
        return GaussianRational(self.real, -self.imag)

    def norm_squared(self) -> Fraction:
        return self.real * self.real + self.imag * self.imag

    def __bool__(self) -> bool:
        return self.real != 0 or self.imag != 0

    def __str__(self) -> str:
        if self.imag == 0:
            return str(self.real)
        if self.real == 0:
            return f"{self.imag}i"
        sign = "+" if self.imag > 0 else "-"
        return f"{self.real}{sign}{abs(self.imag)}i"
