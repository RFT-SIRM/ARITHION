"""Executable correspondence checks for the Q-equality rational semantics.

These tests compare Arithion's integer-pair implementation with the independent
standard-library Fraction semantics. They are regression evidence, not a
formal proof that the Python implementation refines the Lean development.
"""

import random
import unittest
from fractions import Fraction
from math import gcd

from arithion.core.proof_kernel import (
    MAX_INTEGER_DIGITS,
    QAdd,
    QConst,
    QMul,
    QNeg,
    ProofCheckError,
    Rational,
    _Budget,
    _add,
    _evaluate_expression,
    _make_rational,
    _multiply,
    _negate,
)


def q(numerator: int, denominator: int = 1) -> Rational:
    value = Fraction(numerator, denominator)
    return Rational(value.numerator, value.denominator)


def assert_pair_matches(test: unittest.TestCase, actual: Rational, expected: Fraction) -> None:
    test.assertIs(type(actual), Rational)
    test.assertEqual(actual.numerator, expected.numerator)
    test.assertEqual(actual.denominator, expected.denominator)
    test.assertGreater(actual.denominator, 0)
    test.assertEqual(gcd(abs(actual.numerator), actual.denominator), 1)


def expression_shape(expression):
    """Return the syntax-preserving counterpart of Lean's Expr constructors."""
    if type(expression) is QConst:
        return ("const", expression.value.numerator, expression.value.denominator)
    if type(expression) is QAdd:
        return ("add", expression_shape(expression.left), expression_shape(expression.right))
    if type(expression) is QMul:
        return ("mul", expression_shape(expression.left), expression_shape(expression.right))
    if type(expression) is QNeg:
        return ("neg", expression_shape(expression.value))
    raise AssertionError(f"unsupported expression constructor: {type(expression).__name__}")


class RationalPairRefinementTests(unittest.TestCase):
    def test_make_rational_matches_fraction_normalization(self):
        cases = (
            (0, 19), (0, -19), (18, -24), (-18, -24),
            (123456, 7890), (-123456, 7890), (17, 1),
        )
        for numerator, denominator in cases:
            with self.subTest(numerator=numerator, denominator=denominator):
                actual = _make_rational(numerator, denominator)
                assert_pair_matches(self, actual, Fraction(numerator, denominator))

    def test_addition_common_denominators_and_signs(self):
        cases = (
            (q(1, 6), q(1, 3)),
            (q(5, 12), q(-7, 18)),
            (q(-11, 15), q(-2, 5)),
            (q(0), q(-9, 14)),
            (q(1, 35), q(2, 64)),
            (q(13, 21), q(-13, 21)),
            (q(7, 9), q(2, 9)),
        )
        for left, right in cases:
            with self.subTest(left=left, right=right):
                actual = _add(left, right)
                expected = Fraction(left.numerator, left.denominator) + Fraction(
                    right.numerator, right.denominator
                )
                assert_pair_matches(self, actual, expected)

    def test_multiplication_cross_cancellation_and_signs(self):
        cases = (
            (q(2, 3), q(9, 10)),
            (q(-5, 6), q(9, 10)),
            (q(-7, 12), q(-18, 35)),
            (q(0), q(11, 13)),
            (q(10, 21), q(21, 10)),
            (q(17, 19), q(19, 17)),
            (q(25, 42), q(-14, 15)),
        )
        for left, right in cases:
            with self.subTest(left=left, right=right):
                actual = _multiply(left, right)
                expected = Fraction(left.numerator, left.denominator) * Fraction(
                    right.numerator, right.denominator
                )
                assert_pair_matches(self, actual, expected)

    def test_negation_preserves_denominator_and_exact_value(self):
        for value in (q(0), q(1, 7), q(-5, 9), q(123, 1001)):
            with self.subTest(value=value):
                actual = _negate(value)
                expected = -Fraction(value.numerator, value.denominator)
                assert_pair_matches(self, actual, expected)
                self.assertEqual(actual.denominator, value.denominator)

    def test_deterministic_pair_arithmetic_corpus(self):
        rng = random.Random(20261223)
        for index in range(1000):
            left = q(rng.randint(-10**8, 10**8), rng.randint(1, 10**6))
            right = q(rng.randint(-10**8, 10**8), rng.randint(1, 10**6))
            left_f = Fraction(left.numerator, left.denominator)
            right_f = Fraction(right.numerator, right.denominator)
            with self.subTest(index=index, operation="add"):
                assert_pair_matches(self, _add(left, right), left_f + right_f)
            with self.subTest(index=index, operation="mul"):
                assert_pair_matches(self, _multiply(left, right), left_f * right_f)
            with self.subTest(index=index, operation="neg"):
                assert_pair_matches(self, _negate(left), -left_f)

    def test_cross_cancellation_avoids_unnecessary_large_intermediate(self):
        large = 10 ** (MAX_INTEGER_DIGITS - 1) + 1
        left = Rational(large, 1)
        right = Rational(1, large)
        actual = _multiply(left, right)
        assert_pair_matches(self, actual, Fraction(1, 1))

    def test_addition_reduces_after_common_denominator_cancellation(self):
        large = 10 ** (MAX_INTEGER_DIGITS - 1) + 1
        left = Rational(1, large)
        right = Rational(large - 1, large)
        actual = _add(left, right)
        assert_pair_matches(self, actual, Fraction(1, 1))

    def test_zero_denominator_is_not_a_rational_pair(self):
        with self.assertRaisesRegex(ProofCheckError, "division by zero"):
            _make_rational(1, 0)

    def test_pair_normalizer_rejects_boolean_integer_components(self):
        with self.assertRaisesRegex(ProofCheckError, "integer components"):
            _make_rational(True, 1)
        with self.assertRaisesRegex(ProofCheckError, "integer components"):
            _make_rational(1, False)


class ExpressionSemanticsRefinementTests(unittest.TestCase):
    def test_constructor_mapping_preserves_node_kind_and_operand_order(self):
        left = QAdd(QConst(q(1, 2)), QConst(q(2, 3)))
        right = QAdd(QConst(q(2, 3)), QConst(q(1, 2)))
        self.assertEqual(
            expression_shape(left),
            ("add", ("const", 1, 2), ("const", 2, 3)),
        )
        self.assertNotEqual(expression_shape(left), expression_shape(right))
        self.assertEqual(
            expression_shape(QMul(QNeg(QConst(q(3, 5))), QConst(q(7, 11)))),
            ("mul", ("neg", ("const", 3, 5)), ("const", 7, 11)),
        )

    def test_all_four_expression_constructors_match_fraction_semantics(self):
        expression = QAdd(
            QConst(q(1, 6)),
            QMul(QNeg(QConst(q(-2, 5))), QConst(q(15, 7))),
        )
        expected = Fraction(1, 6) + (-Fraction(-2, 5)) * Fraction(15, 7)
        actual = _evaluate_expression(expression, _Budget())
        assert_pair_matches(self, actual, expected)

    def test_deterministic_recursive_expression_corpus(self):
        rng = random.Random(20261224)
        constructors = set()

        def build(depth):
            if depth == 0 or rng.random() < 0.3:
                value = Fraction(rng.randint(-100, 100), rng.randint(1, 29))
                constructors.add(QConst)
                return QConst(Rational(value.numerator, value.denominator)), value
            operation = rng.choice(("add", "mul", "neg"))
            if operation == "neg":
                child, child_value = build(depth - 1)
                constructors.add(QNeg)
                return QNeg(child), -child_value
            left, left_value = build(depth - 1)
            right, right_value = build(depth - 1)
            if operation == "add":
                constructors.add(QAdd)
                return QAdd(left, right), left_value + right_value
            constructors.add(QMul)
            return QMul(left, right), left_value * right_value

        for index in range(500):
            expression, expected = build(5)
            actual = _evaluate_expression(expression, _Budget())
            with self.subTest(index=index):
                assert_pair_matches(self, actual, expected)
        self.assertEqual(constructors, {QConst, QAdd, QMul, QNeg})


if __name__ == "__main__":
    unittest.main()
