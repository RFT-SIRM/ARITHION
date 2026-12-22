import random
import unittest
from fractions import Fraction

from arithion.core.proof_kernel_v2 import (
    MAX_CHECK_NODES, MAX_INTEGER_DIGITS, MAX_TREE_DEPTH, MAX_VARIABLES,
    Assume, CongrAdd, CongrMul, CongrNeg, Equality, Normalize, ProofCheckError,
    ProofContext, QAdd, QConst, QMul, QNeg, QVar, Rational, Refl, Symm, Trans,
    check_proof,
)


def q(n, d=1):
    value = Fraction(n, d)
    return QConst(Rational(value.numerator, value.denominator))


class ConditionalProofKernelTests(unittest.TestCase):
    def test_assume_returns_exact_ordered_context_entry(self):
        context = ProofContext(
            ("x", "y"),
            (
                Equality(QVar(0), q(1)),
                Equality(QVar(1), q(2)),
            ),
        )
        result = check_proof(context, Assume(1))
        self.assertEqual(result, context.assumptions[1])

    def test_all_v01_rules_compose_with_assumptions(self):
        x, y = QVar(0), QVar(1)
        context = ProofContext(
            ("x", "y"),
            (Equality(x, y), Equality(y, q(3))),
        )
        proof = CongrAdd(
            Trans(Assume(0), Assume(1)),
            CongrNeg(Symm(Assume(0))),
        )
        result = check_proof(context, proof)
        self.assertEqual(
            result.left,
            QAdd(x, QNeg(y)),
        )
        self.assertEqual(
            result.right,
            QAdd(q(3), QNeg(x)),
        )

    def test_transitivity_requires_syntactically_identical_middle_expression(self):
        context = ProofContext(
            ("x",),
            (
                Equality(QVar(0), QAdd(q(0), QVar(0))),
                Equality(QVar(0), q(1)),
            ),
        )
        with self.assertRaisesRegex(ProofCheckError, "middle"):
            check_proof(context, Trans(Assume(0), Assume(1)))

    def test_normalize_accepts_only_closed_expressions(self):
        proof = Normalize(
            QAdd(q(1, 6), QMul(q(2, 3), q(3, 4))),
            q(2, 3),
            Rational(2, 3),
        )
        self.assertEqual(check_proof(ProofContext(), proof), Equality(proof.left, proof.right))
        with self.assertRaisesRegex(ProofCheckError, "closed"):
            check_proof(ProofContext(("x",)), Normalize(QVar(0), QVar(0), Rational(0)))

    def test_empty_context_proofs_are_unconditional_fragment_proofs(self):
        result = check_proof(ProofContext(), Refl(q(9)))
        self.assertEqual(result.left, result.right)

    def test_assumption_index_rejects_negative_boolean_and_out_of_range(self):
        context = ProofContext(("x",), (Equality(QVar(0), q(1)),))
        for index in (-1, True, 1, 10**100):
            with self.subTest(index=type(index).__name__):
                with self.assertRaises(ProofCheckError):
                    check_proof(context, Assume(index))

    def test_variable_index_rejects_negative_boolean_and_out_of_range(self):
        for index in (-1, True, 1, 10**100):
            with self.subTest(index=type(index).__name__):
                with self.assertRaises(ProofCheckError):
                    check_proof(ProofContext(("x",)), Refl(QVar(index)))
        with self.assertRaises(ProofCheckError):
            check_proof(ProofContext(), Refl(QVar(0)))

    def test_context_variable_table_must_be_sorted_unique_ascii_identifiers(self):
        invalid_tables = (
            ("y", "x"),
            ("x", "x"),
            ("",),
            ("has space",),
            ("é",),
            ("a" * 129,),
            ("9startsWithDigit",),
        )
        for variables in invalid_tables:
            with self.subTest(variables=variables):
                with self.assertRaises(ProofCheckError):
                    check_proof(ProofContext(variables), Refl(q(1)))

    def test_variable_table_exact_limit(self):
        variables = tuple(f"v{i:04d}" for i in range(MAX_VARIABLES))
        self.assertEqual(check_proof(ProofContext(variables), Refl(q(1))).left, q(1))
        too_many = tuple(f"v{i:04d}" for i in range(MAX_VARIABLES + 1))
        with self.assertRaisesRegex(ProofCheckError, "variable table"):
            check_proof(ProofContext(too_many), Refl(q(1)))

    def test_rational_pair_is_canonical_and_bounded(self):
        for args in ((1, 0), (1, -2), (2, 4), (0, 2), (True, 1)):
            with self.subTest(args=args), self.assertRaises(ProofCheckError):
                Rational(*args)
        with self.assertRaisesRegex(ProofCheckError, "digit limit"):
            Rational(10 ** MAX_INTEGER_DIGITS, 1)

    def test_rejects_unknown_expression_and_proof_classes(self):
        class UnknownExpr:
            pass
        class UnknownProof:
            pass
        with self.assertRaises(ProofCheckError):
            check_proof(ProofContext(), Refl(UnknownExpr()))
        with self.assertRaises(ProofCheckError):
            check_proof(ProofContext(), UnknownProof())

    def test_rejects_forged_noncanonical_rational(self):
        forged = object.__new__(Rational)
        object.__setattr__(forged, "numerator", 2)
        object.__setattr__(forged, "denominator", 4)
        with self.assertRaisesRegex(ProofCheckError, "canonical"):
            check_proof(ProofContext(), Refl(QConst(forged)))

    def test_rejects_excessive_expression_depth(self):
        expression = q(1)
        for _ in range(MAX_TREE_DEPTH + 2):
            expression = QNeg(expression)
        with self.assertRaises(ProofCheckError):
            check_proof(ProofContext(), Refl(expression))

    def test_rejects_excessive_proof_depth(self):
        proof = Refl(q(1))
        for _ in range(MAX_TREE_DEPTH + 2):
            proof = Symm(proof)
        with self.assertRaises(ProofCheckError):
            check_proof(ProofContext(), proof)

    def test_rejects_combined_context_and_proof_node_budget(self):
        # Each assumption is shallow; the combined context and proof exceeds
        # the shared budget while remaining below the depth limit.
        atom = q(1)
        context = ProofContext(
            (),
            tuple(Equality(atom, atom) for _ in range(MAX_CHECK_NODES // 2 + 1)),
        )
        with self.assertRaisesRegex(ProofCheckError, "node budget"):
            check_proof(context, Refl(atom))

    def test_pair_arithmetic_matches_fraction_on_generated_expressions(self):
        rng = random.Random(20261223)

        def build(depth):
            if depth == 0 or rng.random() < 0.3:
                value = Fraction(rng.randint(-100, 100), rng.randint(1, 37))
                return q(value.numerator, value.denominator), value
            op = rng.choice(("add", "mul", "neg"))
            if op == "neg":
                child, value = build(depth - 1)
                return QNeg(child), -value
            left, left_value = build(depth - 1)
            right, right_value = build(depth - 1)
            if op == "add":
                return QAdd(left, right), left_value + right_value
            return QMul(left, right), left_value * right_value

        for _ in range(500):
            expression, expected = build(5)
            proof = Normalize(expression, q(expected.numerator, expected.denominator), Rational(
                expected.numerator, expected.denominator
            ))
            checked = check_proof(ProofContext(), proof)
            self.assertEqual(checked.left, expression)

    def test_intermediate_growth_rejected_after_exact_reduction(self):
        large = 10 ** (MAX_INTEGER_DIGITS - 1) + 1
        left = QConst(Rational(large, 1))
        right = QConst(Rational(large, 1))
        product = QMul(left, right)
        with self.assertRaises(ProofCheckError):
            check_proof(
                ProofContext(),
                Normalize(product, q(0), Rational(0)),
            )


if __name__ == "__main__":
    unittest.main()
