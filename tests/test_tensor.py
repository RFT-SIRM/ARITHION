from fractions import Fraction as Q
import unittest

from arithion.core import (
    Add,
    ApplyTensorMap,
    ComposeTensorMaps,
    ScaleTensorVector,
    Const,
    LinearMapType,
    RAT,
    TensorLinearMapType,
    TensorProductMaps,
    TensorProductVectors,
    TensorVectorType,
    TypeCheckError,
    VectorType,
    evaluate,
    gaussian,
    infer,
    linear_map,
    rational,
    vector,
)
from arithion.core.types import GAUSSIAN_RAT
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import TensorLinearMap, TensorVector
from arithion.domains.vector import Vector


class TensorVectorTests(unittest.TestCase):
    def test_simple_tensor_uses_left_major_lexicographic_order(self):
        left = Vector((Q(1), Q(2)))
        right = Vector((Q(3), Q(5), Q(7)))
        tensor = TensorVector.from_factors(left, right)
        self.assertEqual(tensor.entries, (
            Q(3), Q(5), Q(7), Q(6), Q(10), Q(14)
        ))
        self.assertEqual(tensor.flat_index(1, 2), 5)
        self.assertEqual(tensor.coordinate(1, 2), Q(14))

    def test_tensor_vector_retains_factor_dimensions(self):
        first = TensorVector(2, 3, tuple(Q(i) for i in range(6)))
        second = TensorVector(3, 2, tuple(Q(i) for i in range(6)))
        self.assertEqual(first.dimension, second.dimension)
        self.assertNotEqual(
            TensorVectorType(VectorType(2, RAT), VectorType(3, RAT)),
            TensorVectorType(VectorType(3, RAT), VectorType(2, RAT)),
        )

    def test_tensor_vector_rejects_invalid_sizes_and_payload(self):
        with self.assertRaises(ValueError):
            TensorVector(2, 3, (Q(1), Q(2)))
        with self.assertRaises(ValueError):
            TensorVector(0, 3, ())
        with self.assertRaises(TypeError):
            TensorVector(1, 2, (Q(1), QI(1, 0)))

    def test_tensor_factors_must_use_same_scalar_field(self):
        with self.assertRaisesRegex(TypeError, "same scalar field"):
            TensorVector.from_factors(
                Vector((Q(1), Q(2))),
                Vector((QI(1), QI(2))),
            )

    def test_tensor_coordinate_rejects_invalid_pair(self):
        tensor = TensorVector(2, 2, (Q(1), Q(2), Q(3), Q(4)))
        for pair in ((-1, 0), (2, 0), (0, 2)):
            with self.subTest(pair=pair):
                with self.assertRaises(IndexError):
                    tensor.coordinate(*pair)

    def test_tensor_vector_addition_and_scalar_scaling(self):
        left = TensorVector(2, 2, (Q(1), Q(2), Q(3), Q(4)))
        right = TensorVector(2, 2, (Q(4), Q(3), Q(2), Q(1)))
        self.assertEqual(
            left + right,
            TensorVector(2, 2, (Q(5), Q(5), Q(5), Q(5))),
        )
        self.assertEqual(
            left.scale(Q(2)),
            TensorVector(2, 2, (Q(2), Q(4), Q(6), Q(8))),
        )
        with self.assertRaises(ValueError):
            _ = left + TensorVector(1, 4, (Q(1), Q(2), Q(3), Q(4)))
        with self.assertRaises(TypeError):
            left.scale(QI(1, 0))


class KroneckerMatrixTests(unittest.TestCase):
    def test_rectangular_kronecker_product_has_documented_entries(self):
        a = Matrix(((Q(1), Q(2)), (Q(0), Q(1))))
        b = Matrix(((Q(3),), (Q(4),)))
        self.assertEqual(a.kronecker(b), Matrix((
            (Q(3), Q(6)),
            (Q(4), Q(8)),
            (Q(0), Q(3)),
            (Q(0), Q(4)),
        )))
        self.assertEqual(a.kronecker(b).shape, (4, 2))

    def test_kronecker_product_respects_identity(self):
        left_identity = Matrix.identity(2, Q(1))
        right_identity = Matrix.identity(3, Q(1))
        self.assertEqual(
            left_identity.kronecker(right_identity),
            Matrix.identity(6, Q(1)),
        )

    def test_kronecker_product_preserves_gaussian_exactness(self):
        a = Matrix(((QI(1, 1), QI(0, 1)),))
        b = Matrix(((QI(2, -1),), (QI(0, 3),)))
        self.assertEqual(
            a.kronecker(b),
            Matrix((
                (QI(3, 1), QI(1, 2)),
                (QI(-3, 3), QI(-3, 0)),
            )),
        )


class TensorLinearMapTests(unittest.TestCase):
    def setUp(self):
        self.a = LinearMap(Matrix((
            (Q(1), Q(2)),
            (Q(0), Q(1)),
        )))  # Q^2 -> Q^2
        self.b = LinearMap(Matrix((
            (Q(3),),
            (Q(4),),
        )))  # Q^1 -> Q^2

    def test_tensor_map_matrix_is_kronecker_product(self):
        tensor_map = TensorLinearMap(self.a, self.b)
        self.assertEqual(tensor_map.matrix, self.a.matrix.kronecker(self.b.matrix))
        self.assertEqual(tensor_map.matrix.shape, (4, 2))

    def test_tensor_map_applied_to_simple_tensor_obeys_factor_identity(self):
        left_vector = Vector((Q(2), Q(5)))
        right_vector = Vector((Q(7),))
        tensor_input = TensorVector.from_factors(left_vector, right_vector)

        lhs = TensorLinearMap(self.a, self.b).apply(tensor_input)
        rhs = TensorVector.from_factors(
            self.a.apply(left_vector),
            self.b.apply(right_vector),
        )
        self.assertEqual(lhs, rhs)
        self.assertEqual(lhs.entries, (Q(252), Q(336), Q(105), Q(140)))

    def test_tensor_map_rejects_mismatched_factor_dimensions(self):
        wrong_input = TensorVector(2, 2, tuple(Q(i) for i in range(4)))
        with self.assertRaisesRegex(ValueError, "domain factors"):
            TensorLinearMap(self.a, self.b).apply(wrong_input)

    def test_tensor_map_rejects_different_scalar_fields(self):
        gaussian_map = LinearMap(Matrix(((QI(1),),)))
        with self.assertRaisesRegex(TypeError, "same scalar field"):
            TensorLinearMap(self.a, gaussian_map)

    def test_tensor_map_identity_is_matrix_identity(self):
        left = LinearMap.identity(2, Q(1))
        right = LinearMap.identity(3, Q(1))
        tensor_identity = TensorLinearMap(left, right)
        self.assertEqual(tensor_identity.matrix, Matrix.identity(6, Q(1)))

    def test_tensor_map_applies_to_an_arbitrary_tensor_vector(self):
        tensor_map = TensorLinearMap(self.a, self.b)
        arbitrary = TensorVector(2, 1, (Q(11), Q(-3)))
        expected = tensor_map.matrix @ Matrix(((Q(11),), (Q(-3),)))
        self.assertEqual(
            tensor_map.apply(arbitrary).entries,
            tuple(row[0] for row in expected.data),
        )

    def test_gaussian_tensor_map_application_is_exact(self):
        left = LinearMap(Matrix(((QI(1, 1), QI(0, 1)),)))
        right = LinearMap(Matrix(((QI(2, -1),), (QI(0, 3),))))
        tensor_map = TensorLinearMap(left, right)
        tensor_input = TensorVector(2, 1, (QI(1, 0), QI(0, 1)))
        self.assertEqual(
            tensor_map.apply(tensor_input).entries,
            (QI(1, 2), QI(-3, 0)),
        )

    def test_tensor_of_compositions_matches_composition_of_tensors(self):
        a_outer = LinearMap(Matrix(((Q(1), Q(1)), (Q(0), Q(1)))))
        a_inner = LinearMap(Matrix(((Q(2), Q(0)), (Q(1), Q(1)))))
        b_outer = LinearMap(Matrix(((Q(3),), (Q(1),))))
        b_inner = LinearMap(Matrix(((Q(2), Q(4)),)))
        lhs = TensorLinearMap(
            a_outer.compose(a_inner),
            b_outer.compose(b_inner),
        ).matrix
        rhs = (
            TensorLinearMap(a_outer, b_outer).matrix
            @ TensorLinearMap(a_inner, b_inner).matrix
        )
        self.assertEqual(lhs, rhs)

    def test_tensor_map_compose_matches_factorwise_composition(self):
        outer = TensorLinearMap(self.a, self.b)
        a_inner = LinearMap(Matrix(((Q(2), Q(0)), (Q(1), Q(1)))))
        b_inner = LinearMap(Matrix(((Q(2),),)))
        inner = TensorLinearMap(a_inner, b_inner)
        composed = outer.compose(inner)
        self.assertEqual(composed.matrix, outer.matrix @ inner.matrix)
        self.assertEqual(
            composed,
            TensorLinearMap(
                self.a.compose(a_inner),
                self.b.compose(b_inner),
            ),
        )

    def test_tensor_map_identity_factory(self):
        identity = TensorLinearMap.identity(2, 3, Q(1))
        self.assertEqual(identity.matrix, Matrix.identity(6, Q(1)))
        value = TensorVector(2, 3, tuple(Q(i) for i in range(6)))
        self.assertEqual(identity.apply(value), value)


class TensorTypedIRTests(unittest.TestCase):
    def setUp(self):
        self.a = LinearMap(Matrix((
            (Q(1), Q(2)),
            (Q(0), Q(1)),
        )))
        self.b = LinearMap(Matrix(((Q(3),), (Q(4),))))

    def test_typed_tensor_vector_preserves_both_factor_types(self):
        left = vector(Vector((Q(2), Q(5))), RAT)
        right = vector(Vector((Q(7),)), RAT)
        term = TensorProductVectors(left, right)
        expected = TensorVectorType(VectorType(2, RAT), VectorType(1, RAT))
        self.assertEqual(infer(term), expected)
        self.assertEqual(
            evaluate(term),
            TensorVector.from_factors(Vector((Q(2), Q(5))), Vector((Q(7),))),
        )

    def test_typed_tensor_map_and_application(self):
        a_term = linear_map(self.a, RAT)
        b_term = linear_map(self.b, RAT)
        tensor_map = TensorProductMaps(a_term, b_term)
        expected_map = TensorLinearMapType(
            LinearMapType(VectorType(2, RAT), VectorType(2, RAT)),
            LinearMapType(VectorType(1, RAT), VectorType(2, RAT)),
        )
        self.assertEqual(infer(tensor_map), expected_map)

        left = vector(Vector((Q(2), Q(5))), RAT)
        right = vector(Vector((Q(7),)), RAT)
        tensor_input = TensorProductVectors(left, right)
        application = ApplyTensorMap(tensor_map, tensor_input)
        expected_output = TensorVectorType(VectorType(2, RAT), VectorType(2, RAT))
        self.assertEqual(infer(application), expected_output)
        self.assertEqual(
            evaluate(application).entries,
            (Q(252), Q(336), Q(105), Q(140)),
        )

    def test_typed_tensor_vector_rejects_distinct_fields(self):
        left = vector(Vector((Q(1),)), RAT)
        right = vector(Vector((QI(1),)), GAUSSIAN_RAT)
        with self.assertRaisesRegex(TypeCheckError, "same scalar field"):
            infer(TensorProductVectors(left, right))

    def test_typed_tensor_map_rejects_distinct_fields(self):
        left = linear_map(self.a, RAT)
        right = linear_map(
            LinearMap(Matrix(((QI(1),),))),
            GAUSSIAN_RAT,
        )
        with self.assertRaisesRegex(TypeCheckError, "same scalar field"):
            infer(TensorProductMaps(left, right))

    def test_typed_tensor_map_composition(self):
        outer = TensorProductMaps(
            linear_map(self.a, RAT),
            linear_map(self.b, RAT),
        )
        a_inner = LinearMap(Matrix(((Q(2), Q(0)), (Q(1), Q(1)))))
        b_inner = LinearMap(Matrix(((Q(2),),)))
        inner = TensorProductMaps(
            linear_map(a_inner, RAT),
            linear_map(b_inner, RAT),
        )
        composed = ComposeTensorMaps(outer, inner)
        expected = TensorLinearMapType(
            LinearMapType(VectorType(2, RAT), VectorType(2, RAT)),
            LinearMapType(VectorType(1, RAT), VectorType(2, RAT)),
        )
        self.assertEqual(infer(composed), expected)
        self.assertEqual(
            evaluate(composed).matrix,
            evaluate(outer).matrix @ evaluate(inner).matrix,
        )

    def test_typed_tensor_application_rejects_factor_swap(self):
        tensor_map = TensorProductMaps(
            linear_map(self.a, RAT),
            linear_map(self.b, RAT),
        )
        swapped_input = TensorProductVectors(
            vector(Vector((Q(7),)), RAT),
            vector(Vector((Q(2), Q(5))), RAT),
        )
        with self.assertRaisesRegex(TypeCheckError, "does not match argument type"):
            infer(ApplyTensorMap(tensor_map, swapped_input))

    def test_typed_tensor_vector_addition_and_scaling(self):
        left = TensorProductVectors(
            vector(Vector((Q(1), Q(2))), RAT),
            vector(Vector((Q(3), Q(4))), RAT),
        )
        right = TensorProductVectors(
            vector(Vector((Q(2), Q(1))), RAT),
            vector(Vector((Q(4), Q(3))), RAT),
        )
        summed = Add(left, right)
        self.assertEqual(infer(summed), infer(left))
        self.assertEqual(
            evaluate(summed).entries,
            (Q(11), Q(10), Q(10), Q(11)),
        )
        scaled = ScaleTensorVector(left, rational(Q(3, 2)))
        self.assertEqual(infer(scaled), infer(left))
        self.assertEqual(
            evaluate(scaled).entries,
            (Q(9, 2), Q(6), Q(9), Q(12)),
        )
        with self.assertRaisesRegex(TypeCheckError, "does not match scalar"):
            infer(ScaleTensorVector(left, gaussian(QI(1, 1))))

    def test_tensor_vector_constant_checks_full_type(self):
        malformed = Const(
            TensorVector(3, 2, tuple(Q(i) for i in range(6))),
            TensorVectorType(VectorType(2, RAT), VectorType(3, RAT)),
        )
        with self.assertRaises(TypeCheckError):
            infer(malformed)

    def test_tensor_map_constant_checks_factor_maps(self):
        malformed = Const(
            TensorLinearMap(self.a, self.b),
            TensorLinearMapType(
                LinearMapType(VectorType(3, RAT), VectorType(2, RAT)),
                LinearMapType(VectorType(1, RAT), VectorType(2, RAT)),
            ),
        )
        with self.assertRaises(TypeCheckError):
            infer(malformed)


if __name__ == "__main__":
    unittest.main()
