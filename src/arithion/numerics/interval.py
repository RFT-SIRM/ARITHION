"""Closed rational intervals with exact endpoint arithmetic.

The interval domain encloses real values using rational endpoints. Its
operations are exact; no binary floating-point conversion or outward-rounding
approximation is involved.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


def _as_fraction(value: int | Fraction, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise TypeError(f"{label} must be an int or Fraction; floats are not accepted")
    return Fraction(value)


@dataclass(frozen=True)
class RationalInterval:
    """A non-empty closed interval [lower, upper] with rational endpoints."""

    lower: Fraction
    upper: Fraction

    def __post_init__(self) -> None:
        lower = _as_fraction(self.lower, "lower endpoint")
        upper = _as_fraction(self.upper, "upper endpoint")
        if lower > upper:
            raise ValueError("interval lower endpoint must not exceed its upper endpoint")
        object.__setattr__(self, "lower", lower)
        object.__setattr__(self, "upper", upper)

    @classmethod
    def point(cls, value: int | Fraction) -> RationalInterval:
        exact = _as_fraction(value, "point value")
        return cls(exact, exact)

    @property
    def width(self) -> Fraction:
        return self.upper - self.lower

    @property
    def midpoint(self) -> Fraction:
        return (self.lower + self.upper) / 2

    @property
    def is_point(self) -> bool:
        return self.lower == self.upper

    def contains(self, value: int | Fraction) -> bool:
        exact = _as_fraction(value, "membership value")
        return self.lower <= exact <= self.upper

    def contains_interval(self, other: RationalInterval) -> bool:
        if not isinstance(other, RationalInterval):
            raise TypeError("interval containment requires another RationalInterval")
        return self.lower <= other.lower and other.upper <= self.upper

    def overlaps(self, other: RationalInterval) -> bool:
        if not isinstance(other, RationalInterval):
            raise TypeError("interval overlap requires another RationalInterval")
        return max(self.lower, other.lower) <= min(self.upper, other.upper)

    def intersection(self, other: RationalInterval) -> RationalInterval | None:
        if not isinstance(other, RationalInterval):
            raise TypeError("interval intersection requires another RationalInterval")
        lower = max(self.lower, other.lower)
        upper = min(self.upper, other.upper)
        if lower > upper:
            return None
        return RationalInterval(lower, upper)

    def hull(self, other: RationalInterval) -> RationalInterval:
        if not isinstance(other, RationalInterval):
            raise TypeError("interval hull requires another RationalInterval")
        return RationalInterval(
            min(self.lower, other.lower),
            max(self.upper, other.upper),
        )

    def __add__(self, other: RationalInterval) -> RationalInterval:
        if not isinstance(other, RationalInterval):
            return NotImplemented
        return RationalInterval(
            self.lower + other.lower,
            self.upper + other.upper,
        )

    def __neg__(self) -> RationalInterval:
        return RationalInterval(-self.upper, -self.lower)

    def __sub__(self, other: RationalInterval) -> RationalInterval:
        if not isinstance(other, RationalInterval):
            return NotImplemented
        return self + (-other)

    def __mul__(self, other: RationalInterval) -> RationalInterval:
        if not isinstance(other, RationalInterval):
            return NotImplemented
        products = (
            self.lower * other.lower,
            self.lower * other.upper,
            self.upper * other.lower,
            self.upper * other.upper,
        )
        return RationalInterval(min(products), max(products))

    def reciprocal(self) -> RationalInterval:
        if self.lower <= 0 <= self.upper:
            raise ZeroDivisionError("an interval containing zero has no interval reciprocal")
        return RationalInterval(Fraction(1, 1) / self.upper, Fraction(1, 1) / self.lower)

    def __truediv__(self, other: RationalInterval) -> RationalInterval:
        if not isinstance(other, RationalInterval):
            return NotImplemented
        return self * other.reciprocal()
