from fractions import Fraction
import unittest

from arithion.core import (
    Add, Adjoint, Conjugate, Const, Div, Equal, EvaluationError, Mul, PowInt, RAT, Trace,
    TypeCheckError, evaluate, infer, rational,
)
from arithion.core.terms import gaussian, matrix
from arithion.core.types import GAUSSIAN_RAT, MatrixType
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.matrix import Matrix


class CoreTests(unittest.TestCase):
    def test_exact_rational_evaluation(self):
        expression = Add(rational(Fraction(2, 3)), rational(Fraction(5, 7)))
        self.assertEqual(evaluate(expression), Fraction(29, 21))
        self.assertEqual(infer(expression), RAT)

    def test_matrix_multiplication_and_trace(self):
        left = Matrix(((Fraction(1), Fraction(2)), (Fraction(0), Fraction(1))))
        right = Matrix(((Fraction(2), Fraction(0)), (Fraction(1), Fraction(3))))
        term = Mul(matrix(left, RAT), matrix(right, RAT))
        self.assertEqual(evaluate(term), left @ right)
        self.assertEqual(infer(term), MatrixType(2, 2, RAT))

    def test_equality_returns_bool(self):
        self.assertIs(evaluate(Equal(rational(3), rational(Fraction(6, 2)))), True)

    def test_trace_and_conjugation(self):
        value = Matrix(((QI(1, 2), QI(3, -1)), (QI(0, 4), QI(2, 0))))
        term = matrix(value, GAUSSIAN_RAT)
        self.assertEqual(evaluate(Trace(term)), QI(3, 2))
        self.assertEqual(evaluate(Conjugate(term)), value.conjugate())
        self.assertEqual(evaluate(Conjugate(gaussian(QI(3, 4)))), QI(3, -4))

    def test_rejects_integer_declared_as_rational(self):
        with self.assertRaises(TypeCheckError):
            infer(Const(3, RAT))

    def test_rational_constructor_rejects_float_and_bool(self):
        for value in (0.5, True):
            with self.assertRaises(TypeError):
                rational(value)

    def test_rejects_scalar_domain_mismatch(self):
        with self.assertRaises(TypeCheckError):
            infer(Add(rational(1), gaussian(QI(1))))

    def test_rectangular_matrix_product(self):
        left = Matrix(((Fraction(1), Fraction(2), Fraction(3)),
                       (Fraction(0), Fraction(1), Fraction(4))))
        right = Matrix(((Fraction(2),), (Fraction(1),), (Fraction(0),)))
        term = Mul(matrix(left, RAT), matrix(right, RAT))
        self.assertEqual(infer(term), MatrixType(2, 1, RAT))
        self.assertEqual(evaluate(term), left @ right)

    def test_rejects_matrix_shape_mismatch(self):
        left = matrix(Matrix(((Fraction(1), Fraction(2)),)), RAT)
        right = matrix(Matrix(((Fraction(1),),)), RAT)
        with self.assertRaises(TypeCheckError):
            infer(Mul(left, right))

    def test_adjoint_transposes_and_conjugates(self):
        value = Matrix(((QI(1, 2), QI(3, -1)), (QI(0, 4), QI(2, 0))))
        term = matrix(value, GAUSSIAN_RAT)
        self.assertEqual(evaluate(Adjoint(term)), value.conjugate_transpose())
        self.assertEqual(infer(Adjoint(term)), MatrixType(2, 2, GAUSSIAN_RAT))
        self.assertEqual(evaluate(Adjoint(Adjoint(term))), value)

    def test_adjoint_of_rectangular_matrix(self):
        value = Matrix(((Fraction(1), Fraction(2), Fraction(3)),
                        (Fraction(4), Fraction(5), Fraction(6))))
        term = matrix(value, RAT)
        self.assertEqual(infer(Adjoint(term)), MatrixType(3, 2, RAT))
        self.assertEqual(evaluate(Adjoint(term)).shape, (3, 2))

    def test_adjoint_reverses_product_order(self):
        left = Matrix(((QI(1, 1), QI(0, 1)), (QI(0, -1), QI(1, -1))))
        right = Matrix(((QI(2, 0), QI(1, 1)), (QI(1, -1), QI(3, 0))))
        a, b = matrix(left, GAUSSIAN_RAT), matrix(right, GAUSSIAN_RAT)
        self.assertEqual(evaluate(Adjoint(Mul(a,b))),
                         evaluate(Mul(Adjoint(b), Adjoint(a))))

    def test_exact_scalar_division_over_q_and_qi(self):
        rational_quotient = Div(
            rational(Fraction(2, 3)),
            rational(Fraction(4, 5)),
        )
        self.assertEqual(evaluate(rational_quotient), Fraction(5, 6))
        self.assertEqual(infer(rational_quotient), RAT)

        gaussian_quotient = Div(
            gaussian(QI(1, 2)),
            gaussian(QI(3, -1)),
        )
        self.assertEqual(evaluate(gaussian_quotient), QI(Fraction(1, 10), Fraction(7, 10)))
        self.assertEqual(infer(gaussian_quotient), GAUSSIAN_RAT)

    def test_exact_scalar_division_rejects_zero_and_mixed_domains(self):
        with self.assertRaises(ZeroDivisionError):
            evaluate(Div(rational(1), rational(0)))
        with self.assertRaises(ZeroDivisionError):
            evaluate(Div(gaussian(QI(1, 1)), gaussian(QI(0))))
        with self.assertRaises(TypeCheckError):
            infer(Div(rational(1), gaussian(QI(1))))
        with self.assertRaises(TypeCheckError):
            infer(Div(matrix(Matrix(((Fraction(1),),)), RAT), rational(1)))

    def test_exact_integer_powers_over_q_and_qi(self):
        self.assertEqual(evaluate(PowInt(rational(Fraction(2, 3)), 3)), Fraction(8, 27))
        self.assertEqual(evaluate(PowInt(rational(Fraction(2, 3)), -2)), Fraction(9, 4))
        self.assertEqual(evaluate(PowInt(rational(Fraction(-3, 5)), 0)), Fraction(1))

        gaussian_base = gaussian(QI(1, 1))
        self.assertEqual(evaluate(PowInt(gaussian_base, 3)), QI(-2, 2))
        self.assertEqual(evaluate(PowInt(gaussian_base, -2)), QI(0, Fraction(-1, 2)))
        self.assertEqual(infer(PowInt(gaussian_base, 3)), GAUSSIAN_RAT)

    def test_integer_power_zero_semantics_and_type_boundaries(self):
        self.assertEqual(evaluate(PowInt(rational(0), 3)), Fraction(0))
        with self.assertRaises(EvaluationError):
            evaluate(PowInt(rational(0), 0))
        with self.assertRaises(ZeroDivisionError):
            evaluate(PowInt(rational(0), -1))
        with self.assertRaises(TypeCheckError):
            infer(PowInt(matrix(Matrix(((Fraction(2),),)), RAT), 2))

        for exponent in (True, 2.0):
            with self.subTest(exponent=exponent), self.assertRaises(TypeError):
                PowInt(rational(2), exponent)
        with self.assertRaises(ValueError):
            PowInt(rational(2), 65)

    def test_adjoint_rejects_scalar(self):
        with self.assertRaises(TypeCheckError):
            infer(Adjoint(rational(2)))


if __name__ == "__main__":
    unittest.main()
