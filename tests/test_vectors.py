from fractions import Fraction as Q
import unittest

from arithion.core import (
    ApplyLinearMap,
    ComposeLinearMaps,
    Const,
    FiniteIndexType,
    LinearMapType,
    RAT,
    ScaleVector,
    TypeCheckError,
    VectorIndex,
    VectorType,
    evaluate,
    finite_index,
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
from arithion.domains.vector import FiniteIndex, Vector


class FiniteIndexTests(unittest.TestCase):
    def test_finite_indices_are_zero_based_and_carry_cardinality(self):
        index = FiniteIndex(2, 4)
        self.assertEqual(index.value, 2)
        self.assertEqual(index.size, 4)
        self.assertEqual(infer(finite_index(index)), FiniteIndexType(4))

    def test_finite_index_rejects_out_of_range_and_boolean_values(self):
        cases = (
            (-1, 3, ValueError),
            (3, 3, ValueError),
            (True, 3, TypeError),
            (1, True, TypeError),
        )
        for value, size, error in cases:
            with self.subTest(value=value, size=size):
                with self.assertRaises(error):
                    FiniteIndex(value, size)

    def test_finite_index_type_requires_positive_integer_size(self):
        cases = (
            (0, ValueError),
            (-1, ValueError),
            (True, TypeError),
            (2.5, TypeError),
        )
        for size, error in cases:
            with self.subTest(size=size):
                with self.assertRaises(error):
                    FiniteIndexType(size)


class VectorValueTests(unittest.TestCase):
    def test_vector_rejects_empty_and_mixed_scalar_carriers(self):
        with self.assertRaisesRegex(ValueError, "positive dimension"):
            Vector(())
        with self.assertRaisesRegex(TypeError, "same scalar type"):
            Vector((Q(1), QI(1, 0)))

    def test_vector_access_with_matching_finite_index(self):
        value = Vector((Q(2), Q(3), Q(5)))
        self.assertEqual(value[FiniteIndex(1, 3)], Q(3))
        self.assertEqual(value[2], Q(5))

    def test_vector_rejects_index_from_different_finite_set(self):
        value = Vector((Q(2), Q(3), Q(5)))
        with self.assertRaisesRegex(IndexError, r"not Fin\(3\)"):
            _ = value[FiniteIndex(1, 2)]

    def test_vector_rejects_negative_boolean_and_out_of_range_indices(self):
        value = Vector((Q(2), Q(3)))
        for index in (-1, 2):
            with self.assertRaises(IndexError):
                _ = value[index]
        with self.assertRaises(TypeError):
            _ = value[True]

    def test_vector_addition_subtraction_and_scaling_preserve_dimension(self):
        left = Vector((Q(1), Q(2)))
        right = Vector((Q(3), Q(5)))
        self.assertEqual(left + right, Vector((Q(4), Q(7))))
        self.assertEqual(right - left, Vector((Q(2), Q(3))))
        self.assertEqual(left.scale(Q(3)), Vector((Q(3), Q(6))))
        with self.assertRaises(ValueError):
            _ = left + Vector((Q(1), Q(2), Q(3)))
        with self.assertRaises(TypeError):
            left.scale(QI(1, 0))
        with self.assertRaises(TypeError):
            _ = left + Vector((QI(1, 0), QI(2, 0)))

    def test_vector_type_checks_dimension_and_each_scalar(self):
        good = vector(Vector((Q(1), Q(2))), RAT)
        self.assertEqual(infer(good), VectorType(2, RAT))
        wrong_scalar_field = Const(
            Vector((QI(1), QI(0, 1))),
            VectorType(2, RAT),
        )
        with self.assertRaises(TypeCheckError):
            infer(wrong_scalar_field)
        wrong_length = Const(Vector((Q(1),)), VectorType(2, RAT))
        with self.assertRaises(TypeCheckError):
            infer(wrong_length)


class LinearMapTests(unittest.TestCase):
    def setUp(self):
        self.map_3_to_2 = LinearMap(Matrix((
            (Q(1), Q(2), Q(0)),
            (Q(0), Q(1), Q(1)),
        )))

    def test_rectangular_linear_map_application_is_exact(self):
        argument = Vector((Q(2), Q(1), Q(3)))
        self.assertEqual(
            self.map_3_to_2.apply(argument),
            Vector((Q(4), Q(4))),
        )
        self.assertEqual(self.map_3_to_2.domain_dimension, 3)
        self.assertEqual(self.map_3_to_2.codomain_dimension, 2)

    def test_linear_map_rejects_wrong_domain_dimension(self):
        with self.assertRaisesRegex(ValueError, "domain has dimension 3"):
            self.map_3_to_2.apply(Vector((Q(1), Q(2))))

    def test_composition_uses_outer_times_inner_matrix_order(self):
        outer = self.map_3_to_2
        inner = LinearMap(Matrix((
            (Q(1), Q(0)),
            (Q(0), Q(1)),
            (Q(1), Q(1)),
        )))
        composed = outer.compose(inner)
        value = Vector((Q(3), Q(4)))
        self.assertEqual(
            composed.apply(value),
            outer.apply(inner.apply(value)),
        )
        self.assertEqual(composed.matrix, outer.matrix @ inner.matrix)

    def test_linear_map_rejects_mixed_matrix_scalar_carriers(self):
        with self.assertRaisesRegex(TypeError, "one scalar field"):
            LinearMap(Matrix(((Q(1), QI(0, 1)),)))

    def test_map_rejects_vector_from_different_scalar_field(self):
        with self.assertRaisesRegex(TypeError, "map's scalar field"):
            self.map_3_to_2.apply(Vector((QI(1), QI(2), QI(3))))

    def test_composition_rejects_incompatible_middle_dimensions(self):
        incompatible = LinearMap(Matrix(((Q(1),), (Q(0),))))
        with self.assertRaisesRegex(ValueError, "composition mismatch"):
            self.map_3_to_2.compose(incompatible)

    def test_identity_map_is_neutral_on_both_sides(self):
        identity = LinearMap.identity(3, Q(1))
        value = Vector((Q(2), Q(3), Q(5)))
        self.assertEqual(identity.apply(value), value)
        self.assertEqual(self.map_3_to_2.compose(identity), self.map_3_to_2)

    def test_complex_linear_map_preserves_gaussian_rational_domain(self):
        operator = LinearMap(Matrix(((QI(1, 1), QI(0, 1)),)))
        value = Vector((QI(1, 0), QI(0, 1)))
        self.assertEqual(operator.apply(value), Vector((QI(0, 1),)))

    def test_map_preserves_addition_and_scalar_multiplication_on_exact_samples(self):
        left = Vector((Q(1, 2), Q(2), Q(-1)))
        right = Vector((Q(3), Q(-2, 3), Q(4)))
        scalar = Q(5, 7)
        self.assertEqual(
            self.map_3_to_2.apply(left + right),
            self.map_3_to_2.apply(left) + self.map_3_to_2.apply(right),
        )
        self.assertEqual(
            self.map_3_to_2.apply(left.scale(scalar)),
            self.map_3_to_2.apply(left).scale(scalar),
        )

    def test_composition_rejects_different_scalar_fields(self):
        rational_map = LinearMap(Matrix(((Q(1),),)))
        gaussian_map = LinearMap(Matrix(((QI(1),),)))
        with self.assertRaisesRegex(TypeError, "same scalar field"):
            rational_map.compose(gaussian_map)

    def test_linear_map_type_requires_same_scalar_domain(self):
        with self.assertRaises(TypeError):
            LinearMapType(VectorType(2, RAT), VectorType(3, GAUSSIAN_RAT))


class VectorAndLinearMapTermTests(unittest.TestCase):
    def test_vector_index_term_is_type_checked_and_evaluated(self):
        values = vector(Vector((Q(7), Q(11), Q(13))), RAT)
        selected = VectorIndex(values, finite_index(FiniteIndex(1, 3)))
        self.assertEqual(infer(selected), RAT)
        self.assertEqual(evaluate(selected), Q(11))

    def test_vector_index_rejects_incompatible_finite_set(self):
        values = vector(Vector((Q(7), Q(11), Q(13))), RAT)
        selected = VectorIndex(values, finite_index(FiniteIndex(0, 2)))
        with self.assertRaisesRegex(TypeCheckError, "does not match vector dimension"):
            infer(selected)

    def test_vector_index_rejects_non_index_term(self):
        values = vector(Vector((Q(7), Q(11))), RAT)
        selected = VectorIndex(values, rational(0))
        with self.assertRaisesRegex(TypeCheckError, "finite index type"):
            infer(selected)

    def test_linear_map_application_has_domain_and_codomain_types(self):
        operator = linear_map(self.map_value(), RAT)
        argument = vector(Vector((Q(2), Q(1), Q(3))), RAT)
        application = ApplyLinearMap(operator, argument)
        self.assertEqual(
            infer(operator),
            LinearMapType(VectorType(3, RAT), VectorType(2, RAT)),
        )
        self.assertEqual(infer(application), VectorType(2, RAT))
        self.assertEqual(evaluate(application), Vector((Q(4), Q(4))))

    def test_linear_map_application_rejects_wrong_argument_type(self):
        operator = linear_map(self.map_value(), RAT)
        argument = vector(Vector((Q(2), Q(1))), RAT)
        with self.assertRaisesRegex(TypeCheckError, "does not match argument type"):
            infer(ApplyLinearMap(operator, argument))

    def test_linear_map_constant_rejects_inconsistent_matrix_payload(self):
        malformed = Const(
            LinearMap(Matrix(((Q(1), Q(0)),))),
            LinearMapType(VectorType(3, RAT), VectorType(1, RAT)),
        )
        with self.assertRaises(TypeCheckError):
            infer(malformed)

    def test_scale_vector_is_typed_and_exact(self):
        value = vector(Vector((Q(2, 3), Q(-1, 2))), RAT)
        scaled = ScaleVector(value, rational(Q(3, 5)))
        self.assertEqual(infer(scaled), VectorType(2, RAT))
        self.assertEqual(evaluate(scaled), Vector((Q(2, 5), Q(-3, 10))))

    def test_scale_vector_rejects_wrong_scalar_field(self):
        value = vector(Vector((Q(1), Q(2))), RAT)
        with self.assertRaisesRegex(TypeCheckError, "does not match scalar"):
            infer(ScaleVector(value, gaussian(QI(1, 1))))

    def test_compose_linear_maps_is_typed_and_exact(self):
        outer = linear_map(self.map_value(), RAT)
        inner_value = LinearMap(Matrix((
            (Q(1), Q(0)),
            (Q(0), Q(1)),
            (Q(1), Q(1)),
        )))
        inner = linear_map(inner_value, RAT)
        composed = ComposeLinearMaps(outer, inner)
        expected_type = LinearMapType(VectorType(2, RAT), VectorType(2, RAT))
        self.assertEqual(infer(composed), expected_type)
        self.assertEqual(evaluate(composed), self.map_value().compose(inner_value))

    def test_compose_linear_maps_rejects_mismatched_middle_type(self):
        outer = linear_map(self.map_value(), RAT)
        wrong_inner = linear_map(
            LinearMap(Matrix(((Q(1), Q(0)), (Q(0), Q(1))))), RAT
        )
        with self.assertRaisesRegex(TypeCheckError, "composition mismatch"):
            infer(ComposeLinearMaps(outer, wrong_inner))

    @staticmethod
    def map_value():
        return LinearMap(Matrix((
            (Q(1), Q(2), Q(0)),
            (Q(0), Q(1), Q(1)),
        )))


if __name__ == "__main__":
    unittest.main()
