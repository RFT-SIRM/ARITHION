from fractions import Fraction
import unittest
from arithion.core import Add, Conjugate, Const, Equal, Mul, RAT, Trace, TypeCheckError, evaluate, infer, rational
from arithion.core.terms import matrix
from arithion.core.types import MatrixType
from arithion.domains.matrix import Matrix

class CoreTests(unittest.TestCase):
    def test_exact_rational_evaluation(self):
        expression = Add(rational(Fraction(2, 3)), rational(Fraction(5, 7)))
        self.assertEqual(evaluate(expression), Fraction(29, 21))
        self.assertEqual(infer(expression), RAT)

    def test_matrix_multiplication_and_trace(self):
        left = Matrix(((Fraction(1), Fraction(2)), (Fraction(0), Fraction(1))))
        right = Matrix(((Fraction(2), Fraction(0)), (Fraction(1), Fraction(3))))
        left_term, right_term = matrix(left, RAT), matrix(right, RAT)
        product = Mul(left_term, right_term)
        self.assertEqual(evaluate(product), left @ right)
        self.assertEqual(infer(product), MatrixType(2, 2, RAT))

    def test_equality_returns_bool(self):
        expression = Equal(rational(3), rational(Fraction(6, 2)))
        self.assertIs(evaluate(expression), True)

    def test_trace_and_matrix_conjugation(self):
        from arithion.core.terms import gaussian
        from arithion.core.types import GAUSSIAN_RAT
        from arithion.domains.gaussian import GaussianRational as QI
        value = Matrix(((QI(1, 2), QI(3, -1)), (QI(0, 4), QI(2, 0))))
        term = matrix(value, GAUSSIAN_RAT)
        self.assertEqual(evaluate(Trace(term)), QI(3, 2))
        self.assertEqual(evaluate(Conjugate(term)), value.conjugate())
        self.assertEqual(evaluate(Conjugate(gaussian(QI(3, 4)))), QI(3, -4))

    def test_rational_constructor_rejects_float_and_bool(self):
        for value in (0.5, True):
            with self.assertRaises(TypeError):
                rational(value)

    def test_rejects_implicit_integer_constant(self):
        with self.assertRaises(TypeCheckError):
            infer(Const(3, RAT))

    def test_rejects_scalar_domain_mismatch(self):
        from arithion.core.terms import gaussian
        from arithion.domains.gaussian import GaussianRational
        with self.assertRaises(TypeCheckError):
            infer(Add(rational(1), gaussian(GaussianRational(1))))

    def test_accepts_compatible_rectangular_matrix_product(self):
        left_value = Matrix(((Fraction(1), Fraction(2), Fraction(3)),
                             (Fraction(0), Fraction(1), Fraction(4))))
        right_value = Matrix(((Fraction(2),), (Fraction(1),), (Fraction(0),)))
        expression = Mul(matrix(left_value, RAT), matrix(right_value, RAT))
        self.assertEqual(infer(expression), MatrixType(2, 1, RAT))
        self.assertEqual(evaluate(expression), left_value @ right_value)

    def test_rejects_matrix_shape_mismatch(self):
        left = matrix(Matrix(((Fraction(1), Fraction(2)),)), RAT)
        right = matrix(Matrix(((Fraction(1),),)), RAT)
        with self.assertRaises(TypeCheckError):
            infer(Mul(left, right))

if __name__ == "__main__":
    unittest.main()
