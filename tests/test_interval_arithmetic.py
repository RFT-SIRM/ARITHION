from fractions import Fraction as Q
import unittest

from arithion.numerics import RationalInterval


class RationalIntervalTests(unittest.TestCase):
    def test_exact_endpoint_normalization_and_point(self):
        interval = RationalInterval(Q(3, 2), 2)
        self.assertEqual(interval.lower, Q(3, 2))
        self.assertEqual(interval.upper, Q(2))

    def test_point_width_and_midpoint(self):
        interval = RationalInterval(Q(1, 3), Q(2, 3))
        self.assertEqual(interval.width, Q(1, 3))
        self.assertEqual(interval.midpoint, Q(1, 2))
        point = RationalInterval.point(Q(7, 5))
        self.assertTrue(point.is_point)
        self.assertEqual(point.width, 0)

    def test_addition_subtraction_and_negation(self):
        left = RationalInterval(Q(1, 2), Q(2, 3))
        right = RationalInterval(Q(1, 3), Q(3, 4))
        self.assertEqual(left + right, RationalInterval(Q(5, 6), Q(17, 12)))
        self.assertEqual(left - right, RationalInterval(Q(-1, 4), Q(1, 3)))
        self.assertEqual(-left, RationalInterval(Q(-2, 3), Q(-1, 2)))

    def test_multiplication_handles_all_signs(self):
        cases = (
            (RationalInterval(1, 2), RationalInterval(3, 4), RationalInterval(3, 8)),
            (RationalInterval(-2, -1), RationalInterval(3, 4), RationalInterval(-8, -3)),
            (RationalInterval(-2, 1), RationalInterval(-3, 4), RationalInterval(-8, 6)),
            (RationalInterval(-2, 3), RationalInterval(-4, -1), RationalInterval(-12, 8)),
        )
        for left, right, expected in cases:
            with self.subTest(left=left, right=right):
                self.assertEqual(left * right, expected)

    def test_reciprocal_and_division_on_positive_and_negative_intervals(self):
        positive = RationalInterval(2, 4)
        negative = RationalInterval(-4, -2)
        self.assertEqual(positive.reciprocal(), RationalInterval(Q(1, 4), Q(1, 2)))
        self.assertEqual(negative.reciprocal(), RationalInterval(Q(-1, 2), Q(-1, 4)))
        self.assertEqual(
            RationalInterval(2, 3) / RationalInterval(4, 8),
            RationalInterval(Q(1, 4), Q(3, 4)),
        )

    def test_division_rejects_denominator_interval_containing_zero(self):
        for denominator in (
            RationalInterval(-1, 1),
            RationalInterval(0, 2),
            RationalInterval(-2, 0),
        ):
            with self.subTest(denominator=denominator):
                with self.assertRaises(ZeroDivisionError):
                    RationalInterval.point(1) / denominator

    def test_membership_containment_overlap_intersection_and_hull(self):
        outer = RationalInterval(0, 5)
        inner = RationalInterval(2, 4)
        disjoint = RationalInterval(6, 8)
        self.assertTrue(outer.contains(Q(5, 2)))
        self.assertTrue(outer.contains_interval(inner))
        self.assertTrue(outer.overlaps(inner))
        self.assertFalse(outer.overlaps(disjoint))
        self.assertEqual(outer.intersection(inner), inner)
        self.assertIsNone(outer.intersection(disjoint))
        self.assertEqual(inner.hull(disjoint), RationalInterval(2, 8))

    def test_rejects_empty_intervals_floats_and_booleans(self):
        with self.assertRaises(ValueError):
            RationalInterval(2, 1)
        for value in (0.5, True):
            with self.subTest(value=value), self.assertRaises(TypeError):
                RationalInterval.point(value)

    def test_arithmetic_requires_explicit_interval_operands(self):
        with self.assertRaises(TypeError):
            RationalInterval.point(1) + 2
        with self.assertRaises(TypeError):
            RationalInterval.point(1).contains(0.5)


if __name__ == "__main__":
    unittest.main()
