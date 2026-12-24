from fractions import Fraction as Q
import unittest

from arithion.core import (
    Add,
    Const,
    Lambda,
    Mul,
    RAT,
    TypeCheckError,
    Var,
    evaluate,
    infer,
    matrix,
    rational,
)
from arithion.core.types import GAUSSIAN_RAT
from arithion.domains.gaussian import GaussianRational
from arithion.domains.matrix import Matrix
from arithion.optimization import (
    OptimizationResult,
    RewriteCertificate,
    optimize_constants,
    verify_optimization,
    verify_rewrite_certificate,
)


class ConstantFoldingTests(unittest.TestCase):
    def test_nested_rational_folds_have_replayable_certificates(self):
        term = Add(
            Add(rational(1), rational(2)),
            Mul(rational(3), rational(4)),
        )
        result = optimize_constants(term)
        self.assertEqual(result.term, rational(15))
        self.assertEqual(len(result.certificates), 3)
        self.assertEqual(
            tuple(c.path for c in result.certificates),
            (("left",), ("right",), ()),
        )
        self.assertEqual(evaluate(term), evaluate(result.term))
        self.assertEqual(infer(term), infer(result.term))
        self.assertTrue(verify_optimization(term, result))
        self.assertTrue(all(verify_rewrite_certificate(c) for c in result.certificates))

    def test_gaussian_rational_constant_folding_is_exact(self):
        left = GaussianRational(1, 1)
        right = GaussianRational(2, -1)
        term = Mul(Const(left, GAUSSIAN_RAT), Const(right, GAUSSIAN_RAT))
        result = optimize_constants(term)
        self.assertEqual(result.term.value, GaussianRational(3, 1))
        self.assertEqual(evaluate(term), evaluate(result.term))
        self.assertTrue(verify_optimization(term, result))

    def test_constant_folding_inside_lambda_preserves_open_structure(self):
        term = Lambda(
            "x",
            RAT,
            Add(Var("x"), Add(rational(2), rational(3))),
        )
        result = optimize_constants(term)
        self.assertEqual(result.term.body.right, rational(5))
        self.assertEqual(len(result.certificates), 1)
        self.assertEqual(result.certificates[0].path, ("body", "right"))
        self.assertEqual(infer(term), infer(result.term))
        self.assertTrue(verify_optimization(term, result))

    def test_matrix_products_are_not_rewritten_by_scalar_optimizer(self):
        left = Matrix(((Q(1), Q(0)), (Q(0), Q(1))))
        right = Matrix(((Q(2), Q(0)), (Q(0), Q(2))))
        term = Mul(matrix(left, RAT), matrix(right, RAT))
        result = optimize_constants(term)
        self.assertEqual(result.term, term)
        self.assertEqual(result.certificates, ())
        self.assertEqual(evaluate(result.term), evaluate(term))
        self.assertTrue(verify_optimization(term, result))

    def test_verifier_rejects_forged_rewrite_and_result(self):
        before = Add(rational(1), rational(2))
        forged = RewriteCertificate((), "exact.scalar.add.q.v1", before, rational(4))
        self.assertFalse(verify_rewrite_certificate(forged))
        valid = optimize_constants(before)
        altered = OptimizationResult(rational(99), valid.certificates)
        self.assertFalse(verify_optimization(before, altered))

    def test_optimizer_type_checks_before_rewriting(self):
        bad = Add(rational(1), Const(3, RAT))
        with self.assertRaises(TypeCheckError):
            optimize_constants(bad)


if __name__ == "__main__":
    unittest.main()
