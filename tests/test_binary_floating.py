from fractions import Fraction as Q
import unittest

from arithion.numerics import (
    BinaryFloat,
    BinaryFormat,
    FloatingPointContext,
    RoundingMode,
)


class BinaryFormatTests(unittest.TestCase):
    def setUp(self):
        self.format = BinaryFormat(precision=3, min_exponent=-2, max_exponent=3)
        self.nearest = FloatingPointContext(
            self.format, RoundingMode.NEAREST_TIES_TO_EVEN
        )

    def test_format_boundaries_and_subnormal_quantum(self):
        self.assertEqual(self.format.min_normal, Q(1, 4))
        self.assertEqual(self.format.min_subnormal, Q(1, 16))
        self.assertEqual(self.format.max_finite, Q(14))
        self.assertTrue(self.format.is_representable(Q(1, 16)))
        self.assertTrue(self.format.is_representable(Q(1, 4)))
        self.assertFalse(self.format.is_representable(Q(1, 32)))
        self.assertFalse(self.format.is_representable(Q(15)))

    def test_nearest_ties_to_even(self):
        self.assertEqual(
            self.format.round_fraction(Q(9, 8), RoundingMode.NEAREST_TIES_TO_EVEN),
            Q(1),
        )
        self.assertEqual(
            self.format.round_fraction(Q(11, 8), RoundingMode.NEAREST_TIES_TO_EVEN),
            Q(3, 2),
        )
        self.assertEqual(
            self.format.round_fraction(Q(-9, 8), RoundingMode.NEAREST_TIES_TO_EVEN),
            Q(-1),
        )

    def test_directed_rounding_for_both_signs(self):
        value = Q(101, 100)
        self.assertEqual(
            self.format.round_fraction(value, RoundingMode.TOWARD_POSITIVE),
            Q(5, 4),
        )
        self.assertEqual(
            self.format.round_fraction(value, RoundingMode.TOWARD_NEGATIVE),
            Q(1),
        )
        self.assertEqual(
            self.format.round_fraction(-value, RoundingMode.TOWARD_POSITIVE),
            Q(-1),
        )
        self.assertEqual(
            self.format.round_fraction(-value, RoundingMode.TOWARD_NEGATIVE),
            Q(-5, 4),
        )

    def test_gradual_underflow_and_rounding_to_zero(self):
        self.assertEqual(
            self.format.round_fraction(Q(1, 32), RoundingMode.NEAREST_TIES_TO_EVEN),
            Q(0),
        )
        self.assertEqual(
            self.format.round_fraction(Q(1, 32), RoundingMode.TOWARD_POSITIVE),
            Q(1, 16),
        )
        self.assertEqual(
            self.format.round_fraction(Q(-1, 32), RoundingMode.TOWARD_NEGATIVE),
            Q(-1, 16),
        )
        self.assertEqual(
            self.format.round_fraction(Q(3, 32), RoundingMode.NEAREST_TIES_TO_EVEN),
            Q(1, 8),
        )

    def test_overflow_respects_rounding_then_checks_finite_range(self):
        self.assertEqual(
            self.format.round_fraction(Q(15), RoundingMode.TOWARD_ZERO),
            Q(14),
        )
        with self.assertRaises(OverflowError):
            self.format.round_fraction(Q(15), RoundingMode.NEAREST_TIES_TO_EVEN)
        with self.assertRaises(OverflowError):
            self.format.round_fraction(Q(16), RoundingMode.TOWARD_ZERO)

    def test_binary_float_operations_round_each_exact_result(self):
        context = self.nearest
        one = BinaryFloat.from_fraction(1, context)
        eighth = BinaryFloat.from_fraction(Q(1, 8), context)
        left_associated = (one + eighth) + eighth
        right_associated = one + (eighth + eighth)
        self.assertEqual(left_associated.value, Q(1))
        self.assertEqual(right_associated.value, Q(5, 4))
        self.assertNotEqual(left_associated, right_associated)

    def test_add_subtract_multiply_divide_and_negation(self):
        a = BinaryFloat.from_fraction(Q(3, 2), self.nearest)
        b = BinaryFloat.from_fraction(Q(1, 2), self.nearest)
        self.assertEqual((a + b).value, Q(2))
        self.assertEqual((a - b).value, Q(1))
        self.assertEqual((a * b).value, Q(3, 4))
        self.assertEqual((a / b).value, Q(3))
        self.assertEqual((-a).value, Q(-3, 2))

    def test_rejects_division_by_zero_and_context_mismatch(self):
        one = BinaryFloat.from_fraction(1, self.nearest)
        zero = BinaryFloat.zero(self.nearest)
        other_context = FloatingPointContext(
            self.format, RoundingMode.TOWARD_ZERO
        )
        other = BinaryFloat.from_fraction(1, other_context)
        with self.assertRaises(ZeroDivisionError):
            one / zero
        with self.assertRaises(TypeError):
            one + other

    def test_rejects_nonrepresentable_values_and_inexact_inputs(self):
        with self.assertRaises(ValueError):
            BinaryFloat(Q(1, 3), self.nearest)
        for value in (0.1, True):
            with self.subTest(value=value), self.assertRaises(TypeError):
                BinaryFloat.from_fraction(value, self.nearest)

    def test_invalid_format_parameters_and_context(self):
        with self.assertRaises(ValueError):
            BinaryFormat(1, -2, 3)
        with self.assertRaises(ValueError):
            BinaryFormat(3, 4, 3)
        with self.assertRaises(TypeError):
            FloatingPointContext(self.format, "nearest")


if __name__ == "__main__":
    unittest.main()
