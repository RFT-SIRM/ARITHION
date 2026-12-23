"""A finite software binary-floating-point model with explicit rounding.

This is a deliberately scoped arithmetic model, not a wrapper around Python
float and not a claim of complete IEEE 754 conformance. Values are stored as
exact Fractions that are representable in the selected binary format.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction


def _as_fraction(value: int | Fraction, label: str = "value") -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise TypeError(f"{label} must be an int or Fraction; floats are not accepted")
    return Fraction(value)


def _power_of_two(exponent: int) -> Fraction:
    if exponent >= 0:
        return Fraction(1 << exponent, 1)
    return Fraction(1, 1 << (-exponent))


def _floor_log2(value: Fraction) -> int:
    """Return floor(log2(value)) for a strictly positive rational."""
    if value <= 0:
        raise ValueError("binary exponent is defined here only for positive values")
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    if value < _power_of_two(exponent):
        exponent -= 1
    elif value >= _power_of_two(exponent + 1):
        exponent += 1
    return exponent


class RoundingMode(str, Enum):
    NEAREST_TIES_TO_EVEN = "nearest-ties-to-even"
    TOWARD_ZERO = "toward-zero"
    TOWARD_POSITIVE = "toward-positive"
    TOWARD_NEGATIVE = "toward-negative"


def _round_nonnegative(
    value: Fraction,
    mode: RoundingMode,
    sign: int,
) -> int:
    """Round a nonnegative rational to an integer under a signed mode."""
    quotient, remainder = divmod(value.numerator, value.denominator)
    if remainder == 0:
        return quotient

    if mode is RoundingMode.NEAREST_TIES_TO_EVEN:
        twice_remainder = 2 * remainder
        if twice_remainder > value.denominator:
            return quotient + 1
        if twice_remainder == value.denominator and quotient % 2 == 1:
            return quotient + 1
        return quotient

    if mode is RoundingMode.TOWARD_POSITIVE and sign > 0:
        return quotient + 1
    if mode is RoundingMode.TOWARD_NEGATIVE and sign < 0:
        return quotient + 1
    return quotient


@dataclass(frozen=True)
class BinaryFormat:
    """Finite binary format with precision p and normal exponents [emin, emax].

    Normal values have the form m * 2 ** (e - p + 1), where
    2 ** (p - 1) <= m < 2 ** p and emin <= e <= emax.
    Subnormal values use the fixed quantum 2 ** (emin - p + 1).
    """

    precision: int
    min_exponent: int
    max_exponent: int

    def __post_init__(self) -> None:
        if isinstance(self.precision, bool) or not isinstance(self.precision, int):
            raise TypeError("precision must be an integer")
        if self.precision < 2:
            raise ValueError("precision must be at least 2 bits")
        for value, label in (
            (self.min_exponent, "minimum exponent"),
            (self.max_exponent, "maximum exponent"),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{label} must be an integer")
        if self.min_exponent > self.max_exponent:
            raise ValueError("minimum exponent must not exceed maximum exponent")

    @property
    def min_normal(self) -> Fraction:
        return _power_of_two(self.min_exponent)

    @property
    def min_subnormal(self) -> Fraction:
        return _power_of_two(self.min_exponent - self.precision + 1)

    @property
    def max_finite(self) -> Fraction:
        return Fraction((1 << self.precision) - 1, 1) * _power_of_two(
            self.max_exponent - self.precision + 1
        )

    def is_representable(self, value: int | Fraction) -> bool:
        exact = _as_fraction(value)
        magnitude = abs(exact)
        if magnitude == 0:
            return True
        if magnitude > self.max_finite:
            return False
        exponent = _floor_log2(magnitude)
        if exponent > self.max_exponent:
            return False
        quantum_exponent = max(exponent, self.min_exponent) - self.precision + 1
        units = magnitude / _power_of_two(quantum_exponent)
        return units.denominator == 1

    def round_fraction(
        self,
        value: int | Fraction,
        mode: RoundingMode,
    ) -> Fraction:
        """Round an exact rational once to this format under the given mode.

        Gradual underflow is supported. Overflow is reported when the rounded
        result lies outside the finite format; NaN, infinities, and signed zero
        are not represented by this model.
        """
        exact = _as_fraction(value)
        if not isinstance(mode, RoundingMode):
            raise TypeError("mode must be a RoundingMode value")
        if exact == 0:
            return Fraction(0)

        sign = 1 if exact > 0 else -1
        magnitude = abs(exact)
        exponent = _floor_log2(magnitude)
        quantum_exponent = max(exponent, self.min_exponent) - self.precision + 1
        quantum = _power_of_two(quantum_exponent)
        units = magnitude / quantum
        rounded_units = _round_nonnegative(units, mode, sign)
        rounded_magnitude = rounded_units * quantum

        if rounded_magnitude > self.max_finite:
            raise OverflowError("rounded value exceeds the finite binary format")
        return rounded_magnitude if sign > 0 else -rounded_magnitude


@dataclass(frozen=True)
class FloatingPointContext:
    format: BinaryFormat
    rounding_mode: RoundingMode = RoundingMode.NEAREST_TIES_TO_EVEN

    def __post_init__(self) -> None:
        if not isinstance(self.format, BinaryFormat):
            raise TypeError("format must be a BinaryFormat")
        if not isinstance(self.rounding_mode, RoundingMode):
            raise TypeError("rounding_mode must be a RoundingMode")


@dataclass(frozen=True)
class BinaryFloat:
    """One finite value in an explicit format and rounding context."""

    value: Fraction
    context: FloatingPointContext

    def __post_init__(self) -> None:
        exact = _as_fraction(self.value)
        if not isinstance(self.context, FloatingPointContext):
            raise TypeError("context must be a FloatingPointContext")
        if not self.context.format.is_representable(exact):
            raise ValueError("value is not representable in the selected binary format")
        object.__setattr__(self, "value", exact)

    @classmethod
    def from_fraction(
        cls,
        value: int | Fraction,
        context: FloatingPointContext,
    ) -> BinaryFloat:
        if not isinstance(context, FloatingPointContext):
            raise TypeError("context must be a FloatingPointContext")
        rounded = context.format.round_fraction(value, context.rounding_mode)
        return cls(rounded, context)

    @classmethod
    def zero(cls, context: FloatingPointContext) -> BinaryFloat:
        return cls(Fraction(0), context)

    def _check_context(self, other: BinaryFloat) -> None:
        if not isinstance(other, BinaryFloat):
            raise TypeError("binary floating-point operations require BinaryFloat operands")
        if self.context != other.context:
            raise TypeError("binary floating-point operands must have identical contexts")

    def __add__(self, other: BinaryFloat) -> BinaryFloat:
        self._check_context(other)
        return BinaryFloat.from_fraction(self.value + other.value, self.context)

    def __sub__(self, other: BinaryFloat) -> BinaryFloat:
        self._check_context(other)
        return BinaryFloat.from_fraction(self.value - other.value, self.context)

    def __mul__(self, other: BinaryFloat) -> BinaryFloat:
        self._check_context(other)
        return BinaryFloat.from_fraction(self.value * other.value, self.context)

    def __truediv__(self, other: BinaryFloat) -> BinaryFloat:
        self._check_context(other)
        if other.value == 0:
            raise ZeroDivisionError("binary floating-point division by zero")
        return BinaryFloat.from_fraction(self.value / other.value, self.context)

    def __neg__(self) -> BinaryFloat:
        return BinaryFloat(-self.value, self.context)

    @property
    def is_zero(self) -> bool:
        return self.value == 0
