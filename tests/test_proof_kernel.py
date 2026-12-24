import unittest
import random
from fractions import Fraction

from arithion.core.proof_kernel import (
    CongrAdd, CongrMul, CongrNeg, MAX_CHECK_NODES, MAX_INTEGER_DIGITS, Normalize, ProofCheckError,
    QAdd, QConst, QMul, QNeg, Rational, Refl, Symm, Trans, check_proof,
)


def q(n, d=1):
    return QConst(Rational(n, d))


class RationalKernelTests(unittest.TestCase):
    def test_canonical_rational_invariants(self):
        for n, d in ((1, 0), (1, -2), (2, 4), (0, 2), (True, 1)):
            with self.subTest(n=n, d=d), self.assertRaises(ProofCheckError):
                Rational(n, d)

    def test_integer_digit_limit_is_enforced_without_decimal_conversion(self):
        with self.assertRaisesRegex(ProofCheckError, "digit limit"):
            Rational(10 ** MAX_INTEGER_DIGITS, 1)

    def test_exact_normalization(self):
        left = QAdd(q(1, 6), QMul(q(2, 3), q(3, 4)))
        right = q(2, 3)
        proof = Normalize(left, right, Rational(2, 3))
        self.assertEqual(check_proof(proof).left, left)
        self.assertEqual(check_proof(proof).right, right)

    def test_kernel_arithmetic_matches_independent_fraction_oracle(self):
        rng = random.Random(20261221)

        def build(depth):
            if depth == 0 or rng.random() < 0.35:
                denominator = rng.randint(1, 17)
                numerator = rng.randint(-25, 25)
                value = Fraction(numerator, denominator)
                return q(value.numerator, value.denominator), value
            choice = rng.choice(("add", "mul", "neg"))
            if choice == "neg":
                expr, value = build(depth - 1)
                return QNeg(expr), -value
            left_expr, left_value = build(depth - 1)
            right_expr, right_value = build(depth - 1)
            if choice == "add":
                return QAdd(left_expr, right_expr), left_value + right_value
            return QMul(left_expr, right_expr), left_value * right_value

        for _ in range(128):
            left_expr, left_value = build(4)
            right_expr, right_value = build(4)
            if left_value != right_value:
                right_expr = q(left_value.numerator, left_value.denominator)
            proof = Normalize(
                left_expr,
                right_expr,
                Rational(left_value.numerator, left_value.denominator),
            )
            checked = check_proof(proof)
            self.assertEqual(checked.left, left_expr)
            self.assertEqual(checked.right, right_expr)

    def test_rejects_false_normalization(self):
        proof = Normalize(QAdd(q(1), q(2)), q(4), Rational(4))
        with self.assertRaisesRegex(ProofCheckError, "unequal"):
            check_proof(proof)

    def test_rejects_wrong_normal_form(self):
        proof = Normalize(QAdd(q(1), q(2)), q(3), Rational(4))
        with self.assertRaisesRegex(ProofCheckError, "normal form"):
            check_proof(proof)

    def test_reflexivity(self):
        expr = QAdd(q(1), q(2))
        result = check_proof(Refl(expr))
        self.assertEqual(result.left, expr)
        self.assertEqual(result.right, expr)

    def test_symmetry(self):
        proof = Normalize(q(1, 2), QMul(q(1), q(1, 2)), Rational(1, 2))
        result = check_proof(Symm(proof))
        self.assertEqual(result.left, proof.right)
        self.assertEqual(result.right, proof.left)

    def test_transitivity(self):
        a, b, c = q(1), QAdd(q(0), q(1)), QMul(q(1), q(1))
        first = Normalize(a, b, Rational(1))
        second = Normalize(b, c, Rational(1))
        result = check_proof(Trans(first, second))
        self.assertEqual((result.left, result.right), (a, c))

    def test_transitivity_requires_identical_middle_term(self):
        first = Normalize(q(1), QAdd(q(0), q(1)), Rational(1))
        second = Normalize(QMul(q(1), q(1)), q(1), Rational(1))
        with self.assertRaisesRegex(ProofCheckError, "middle"):
            check_proof(Trans(first, second))

    def test_additive_congruence(self):
        p = Normalize(q(1), QAdd(q(0), q(1)), Rational(1))
        result = check_proof(CongrAdd(p, Refl(q(2))))
        self.assertEqual(result.left, QAdd(q(1), q(2)))
        self.assertEqual(result.right, QAdd(QAdd(q(0), q(1)), q(2)))

    def test_multiplicative_congruence(self):
        p = Normalize(q(2), QAdd(q(1), q(1)), Rational(2))
        result = check_proof(CongrMul(p, Refl(q(3))))
        self.assertEqual(result.left, QMul(q(2), q(3)))
        self.assertEqual(result.right, QMul(QAdd(q(1), q(1)), q(3)))

    def test_negation_congruence(self):
        p = Normalize(q(2), QAdd(q(1), q(1)), Rational(2))
        result = check_proof(CongrNeg(p))
        self.assertEqual(result.left, QNeg(q(2)))
        self.assertEqual(result.right, QNeg(QAdd(q(1), q(1))))

    def test_composed_proof_uses_only_checked_rules(self):
        p = Normalize(q(2), QAdd(q(1), q(1)), Rational(2))
        proof = CongrAdd(Symm(p), Refl(q(5)))
        equality = check_proof(proof)
        self.assertEqual(equality.left, QAdd(QAdd(q(1), q(1)), q(5)))
        self.assertEqual(equality.right, QAdd(q(2), q(5)))

    def test_normalization_preserves_original_operand_order(self):
        # The equality is checked numerically in Q; the proposition retains its syntax.
        proof = Normalize(QMul(q(2), q(3)), QMul(q(3), q(2)), Rational(6))
        self.assertEqual(check_proof(proof).left, QMul(q(2), q(3)))

    def test_rejects_unknown_expression_node(self):
        class Unknown:
            pass
        with self.assertRaisesRegex(ProofCheckError, "unsupported rational expression"):
            check_proof(Refl(Unknown()))

    def test_rejects_unknown_proof_rule(self):
        class UnknownProof:
            pass
        with self.assertRaisesRegex(ProofCheckError, "unsupported proof rule"):
            check_proof(UnknownProof())

    def test_rejects_forged_noncanonical_constant(self):
        forged = object.__new__(Rational)
        object.__setattr__(forged, "numerator", 2)
        object.__setattr__(forged, "denominator", 4)
        with self.assertRaisesRegex(ProofCheckError, "not canonical"):
            check_proof(Refl(QConst(forged)))

    def test_rejects_excessive_expression_depth(self):
        expr = q(1)
        for _ in range(110):
            expr = QNeg(expr)
        with self.assertRaises(ProofCheckError):
            check_proof(Refl(expr))

    def test_rejects_excessive_proof_nodes(self):
        proof = Refl(q(1))
        for _ in range(1100):
            proof = Symm(proof)
        with self.assertRaises(ProofCheckError):
            check_proof(proof)

    def test_rational_arithmetic_cross_cancellation(self):
        left = q(10**100 + 1, 10**90 + 3)
        right = q(10**90 + 3, 10**100 + 1)
        result = check_proof(Normalize(QMul(left, right), q(1), Rational(1)))
        self.assertEqual(result.right, q(1))


if __name__ == "__main__":
    unittest.main()
