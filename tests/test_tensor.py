from fractions import Fraction as Q
import unittest

from arithion.core import (
    Add,
    ApplyTensorMap,
    ApplyTensorSpaceMap,
    ComposeTensorMaps,
    ComposeTensorSpaceMaps,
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
    tensor_associator,
    tensor_swap,
    tensor_unit,
    tensor_left_unitor,
    tensor_right_unitor,
    rational,
    vector,
)
from arithion.core.types import (
    GAUSSIAN_RAT, TensorSpaceMapType, TensorUnitType,
)
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import (
    TensorLinearMap, TensorShape, TensorSpaceMap, TensorUnitShape,
    TensorUnitValue, TensorVector, UNIT_SHAPE,
)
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



class RecursiveTensorRuntimeTests(unittest.TestCase):
    def test_nested_tensor_vector_retains_exact_parenthesization(self):
        a = Vector((Q(1), Q(2)))
        b = Vector((Q(3), Q(4), Q(5)))
        c = Vector((Q(6), Q(7)))
        left_associated = TensorVector.from_factors(
            TensorVector.from_factors(a, b), c
        )
        right_associated = TensorVector.from_factors(
            a, TensorVector.from_factors(b, c)
        )
        self.assertEqual(left_associated.entries, right_associated.entries)
        self.assertEqual(
            left_associated.shape,
            TensorShape(TensorShape(2, 3), 2),
        )
        self.assertEqual(
            right_associated.shape,
            TensorShape(2, TensorShape(3, 2)),
        )
        self.assertNotEqual(left_associated.shape, right_associated.shape)

    def test_associator_and_inverse_preserve_all_coordinates(self):
        a = Vector((Q(1), Q(2)))
        b = Vector((Q(3), Q(4), Q(5)))
        c = Vector((Q(6), Q(7)))
        source = TensorVector.from_factors(
            TensorVector.from_factors(a, b), c
        )
        associator = TensorSpaceMap.associator(2, 3, 2)
        target = associator.apply(source)
        self.assertEqual(
            target.shape,
            TensorShape(2, TensorShape(3, 2)),
        )
        self.assertEqual(target.entries, source.entries)
        self.assertEqual(associator.inverse().apply(target), source)
        self.assertEqual(
            associator.inverse().compose(associator),
            TensorSpaceMap.identity(source.shape),
        )

    def test_structural_map_snapshots_indices_and_rejects_boolean_indices(self):
        supplied = [0, 1]
        structural_map = TensorSpaceMap(2, 2, supplied)
        supplied[0] = 1
        self.assertEqual(structural_map.index_map, (0, 1))
        self.assertIsInstance(structural_map.index_map, tuple)
        with self.assertRaisesRegex(TypeError, "not booleans"):
            TensorSpaceMap(2, 2, (False, 1))
        with self.assertRaises(TypeError):
            TensorSpaceMap(2, 2, (0.0, 1))

    def test_swap_uses_exact_rectangular_index_permutation(self):
        source = TensorVector(2, 3, (Q(0), Q(1), Q(2), Q(3), Q(4), Q(5)))
        swap = TensorSpaceMap.swap(2, 3)
        target = swap.apply(source)
        self.assertEqual(target.shape, TensorShape(3, 2))
        self.assertEqual(target.entries, (Q(0), Q(3), Q(1), Q(4), Q(2), Q(5)))
        self.assertEqual(swap.inverse().apply(target), source)
        self.assertEqual(swap.inverse().compose(swap), TensorSpaceMap.identity(source.shape))

    def test_swap_matrix_is_exact_permutation_matrix(self):
        swap = TensorSpaceMap.swap(2, 3)
        self.assertEqual(
            swap.matrix(Q(1)),
            Matrix((
                (Q(1), Q(0), Q(0), Q(0), Q(0), Q(0)),
                (Q(0), Q(0), Q(0), Q(1), Q(0), Q(0)),
                (Q(0), Q(1), Q(0), Q(0), Q(0), Q(0)),
                (Q(0), Q(0), Q(0), Q(0), Q(1), Q(0)),
                (Q(0), Q(0), Q(1), Q(0), Q(0), Q(0)),
                (Q(0), Q(0), Q(0), Q(0), Q(0), Q(1)),
            )),
        )

    def test_structural_tensor_map_preserves_nested_factor_trees(self):
        associator = TensorSpaceMap.associator(
            TensorShape(2, 3), 2, 4
        )
        self.assertEqual(
            associator.domain_shape,
            TensorShape(TensorShape(TensorShape(2, 3), 2), 4),
        )
        self.assertEqual(
            associator.codomain_shape,
            TensorShape(TensorShape(2, 3), TensorShape(2, 4)),
        )

    def test_recursive_tensor_linear_map_and_identity(self):
        a = LinearMap(Matrix(((Q(1), Q(2)), (Q(0), Q(1)))))
        b = LinearMap(Matrix(((Q(3),), (Q(4),))))
        c = LinearMap(Matrix(((Q(2), Q(1)),)))
        nested = TensorLinearMap(TensorLinearMap(a, b), c)
        value = TensorVector.from_factors(
            TensorVector.from_factors(
                Vector((Q(1), Q(2))),
                Vector((Q(3),)),
            ),
            Vector((Q(4), Q(5))),
        )
        result = nested.apply(value)
        self.assertEqual(result.shape, TensorShape(TensorShape(2, 2), 1))
        self.assertEqual(result.dimension, 4)
        identity = TensorLinearMap.identity(TensorShape(2, 3), 2, Q(1))
        self.assertEqual(identity.matrix, Matrix.identity(12, Q(1)))
        arbitrary = TensorVector(
            TensorShape(2, 3), 2, tuple(Q(i) for i in range(12))
        )
        self.assertEqual(identity.apply(arbitrary), arbitrary)

    def test_recursive_tensor_map_rejects_different_factor_tree(self):
        a = LinearMap(Matrix.identity(2, Q(1)))
        b = LinearMap(Matrix.identity(3, Q(1)))
        c = LinearMap(Matrix.identity(6, Q(1)))
        nested = TensorLinearMap(a, b)
        wrong = TensorVector(6, 1, tuple(Q(i) for i in range(6)))
        with self.assertRaisesRegex(ValueError, "factor trees"):
            nested.apply(wrong)

    def test_recursive_tensor_map_composition_preserves_factor_tree(self):
        outer_a = LinearMap(Matrix(((Q(1), Q(2)),)))
        outer_b = LinearMap(Matrix(((Q(3), Q(4)),)))
        outer_c = LinearMap(Matrix(((Q(5), Q(6), Q(7)),)))
        inner_a = LinearMap(Matrix(((Q(1), Q(0)), (Q(0), Q(1)))))
        inner_b = LinearMap(Matrix(((Q(2),), (Q(3),))))
        inner_c = LinearMap(Matrix(((Q(1), Q(0), Q(0)), (Q(0), Q(1), Q(0)), (Q(0), Q(0), Q(1)))))

        outer = TensorLinearMap(TensorLinearMap(outer_a, outer_b), outer_c)
        inner = TensorLinearMap(TensorLinearMap(inner_a, inner_b), inner_c)
        composed = outer.compose(inner)
        self.assertEqual(composed.matrix, outer.matrix @ inner.matrix)
        self.assertEqual(
            composed,
            TensorLinearMap(
                TensorLinearMap(outer_a.compose(inner_a), outer_b.compose(inner_b)),
                outer_c.compose(inner_c),
            ),
        )


class TensorCoherenceTests(unittest.TestCase):
    def test_pentagon_commutes_as_exact_basis_permutations(self):
        a, b, c, d = 2, 3, 2, 2
        alpha_abc = TensorSpaceMap.associator(a, b, c)
        alpha_a_bc_d = TensorSpaceMap.associator(a, TensorShape(b, c), d)
        alpha_bcd = TensorSpaceMap.associator(b, c, d)
        alpha_ab_cd = TensorSpaceMap.associator(TensorShape(a, b), c, d)
        alpha_a_b_cd = TensorSpaceMap.associator(a, b, TensorShape(c, d))

        path_left = alpha_abc.tensor(TensorSpaceMap.identity(d))
        path_left = alpha_a_bc_d.compose(path_left)
        path_left = TensorSpaceMap.identity(a).tensor(alpha_bcd).compose(path_left)

        path_right = alpha_ab_cd
        path_right = alpha_a_b_cd.compose(path_right)
        self.assertEqual(path_left.domain_shape, path_right.domain_shape)
        self.assertEqual(path_left.codomain_shape, path_right.codomain_shape)
        self.assertEqual(path_left.index_map, path_right.index_map)
        self.assertEqual(path_left, path_right)

    def test_first_hexagon_commutes(self):
        a, b, c = 2, 3, 2
        alpha_abc = TensorSpaceMap.associator(a, b, c)
        alpha_bac = TensorSpaceMap.associator(b, a, c)
        alpha_bca = TensorSpaceMap.associator(b, c, a)
        swap_ab = TensorSpaceMap.swap(a, b)
        swap_ac = TensorSpaceMap.swap(a, c)
        identity_b = TensorSpaceMap.identity(b)
        identity_c = TensorSpaceMap.identity(c)

        path = alpha_abc.inverse()
        path = swap_ab.tensor(identity_c).compose(path)
        path = alpha_bac.compose(path)
        path = identity_b.tensor(swap_ac).compose(path)
        path = alpha_bca.inverse().compose(path)

        direct = TensorSpaceMap.swap(a, TensorShape(b, c))
        self.assertEqual(path.domain_shape, direct.domain_shape)
        self.assertEqual(path.codomain_shape, direct.codomain_shape)
        self.assertEqual(path.index_map, direct.index_map)

    def test_second_hexagon_commutes(self):
        a, b, c = 2, 3, 2
        alpha_abc = TensorSpaceMap.associator(a, b, c)
        alpha_acb = TensorSpaceMap.associator(a, c, b)
        alpha_cab = TensorSpaceMap.associator(c, a, b)
        swap_bc = TensorSpaceMap.swap(b, c)
        swap_ac = TensorSpaceMap.swap(a, c)
        identity_a = TensorSpaceMap.identity(a)
        identity_b = TensorSpaceMap.identity(b)

        path = alpha_abc
        path = identity_a.tensor(swap_bc).compose(path)
        path = alpha_acb.inverse().compose(path)
        path = swap_ac.tensor(identity_b).compose(path)
        path = alpha_cab.compose(path)

        direct = TensorSpaceMap.swap(TensorShape(a, b), c)
        self.assertEqual(path.domain_shape, direct.domain_shape)
        self.assertEqual(path.codomain_shape, direct.codomain_shape)
        self.assertEqual(path.index_map, direct.index_map)

    def test_naturality_of_swap_for_factor_maps(self):
        # Both swaps are non-trivial: A : Q^2 -> Q^3, B : Q^3 -> Q^2.
        a = LinearMap(Matrix((
            (Q(1), Q(2)),
            (Q(0), Q(1)),
            (Q(1), Q(0)),
        )))
        b = LinearMap(Matrix((
            (Q(2), Q(1), Q(0)),
            (Q(0), Q(1), Q(3)),
        )))
        swap_codomain = TensorSpaceMap.swap(3, 2)
        swap_domain = TensorSpaceMap.swap(2, 3)
        tensor_ab = TensorLinearMap(a, b).matrix
        tensor_ba = TensorLinearMap(b, a).matrix
        lhs = swap_codomain.matrix(Q(1)) @ tensor_ab
        rhs = tensor_ba @ swap_domain.matrix(Q(1))
        self.assertEqual(lhs.shape, (6, 6))
        self.assertEqual(rhs.shape, (6, 6))
        self.assertEqual(lhs, rhs)


class TensorCoherenceTypedIRTests(unittest.TestCase):
    def test_associator_is_type_checked_and_evaluated(self):
        a = VectorType(2, RAT)
        b = VectorType(3, RAT)
        c = VectorType(2, RAT)
        associator = tensor_associator(a, b, c)
        source = TensorProductVectors(
            TensorProductVectors(
                vector(Vector((Q(1), Q(2))), RAT),
                vector(Vector((Q(3), Q(4), Q(5))), RAT),
            ),
            vector(Vector((Q(6), Q(7))), RAT),
        )
        application = ApplyTensorSpaceMap(associator, source)
        self.assertEqual(infer(application), TensorVectorType(a, TensorVectorType(b, c)))
        value = evaluate(application)
        self.assertEqual(value.shape, TensorShape(2, TensorShape(3, 2)))
        self.assertEqual(value.entries, evaluate(source).entries)

    def test_swap_is_type_checked_and_evaluated(self):
        a = VectorType(2, RAT)
        b = VectorType(3, RAT)
        swap = tensor_swap(a, b)
        source = TensorProductVectors(
            vector(Vector((Q(1), Q(2))), RAT),
            vector(Vector((Q(3), Q(4), Q(5))), RAT),
        )
        application = ApplyTensorSpaceMap(swap, source)
        self.assertEqual(infer(application), TensorVectorType(b, a))
        self.assertEqual(
            evaluate(application).entries,
            (Q(3), Q(6), Q(4), Q(8), Q(5), Q(10)),
        )

    def test_structural_map_type_rejects_wrong_tree_with_same_dimension(self):
        a = VectorType(2, RAT)
        b = VectorType(3, RAT)
        c = VectorType(6, RAT)
        associator = tensor_associator(a, b, a)
        wrong = TensorProductVectors(
            vector(Vector(tuple(Q(i) for i in range(6))), RAT),
            vector(Vector((Q(1), Q(2))), RAT),
        )
        with self.assertRaisesRegex(TypeCheckError, "domain does not match"):
            infer(ApplyTensorSpaceMap(associator, wrong))

    def test_structural_map_composition_has_exact_endpoints(self):
        a = VectorType(2, RAT)
        b = VectorType(3, RAT)
        c = VectorType(2, RAT)
        assoc = tensor_associator(a, b, c)
        reverse = Const(
            evaluate(assoc).inverse(),
            TensorSpaceMapType(infer(assoc).codomain, infer(assoc).domain),
        )
        composite = ComposeTensorSpaceMaps(reverse, assoc)
        self.assertEqual(infer(composite), TensorSpaceMapType(infer(assoc).domain, infer(assoc).domain))
        self.assertEqual(evaluate(composite), TensorSpaceMap.identity(TensorShape(TensorShape(2, 3), 2)))

    def test_recursive_typed_tensor_map_and_composition(self):
        identity_2 = LinearMap(Matrix.identity(2, Q(1)))
        identity_3 = LinearMap(Matrix.identity(3, Q(1)))
        map_2_to_1 = LinearMap(Matrix(((Q(1), Q(2)),)))
        map_1_to_2 = LinearMap(Matrix(((Q(3),), (Q(4),))))
        inner_left = TensorProductMaps(
            linear_map(identity_2, RAT),
            linear_map(map_1_to_2, RAT),
        )
        outer_left = TensorProductMaps(
            linear_map(map_2_to_1, RAT),
            linear_map(identity_2, RAT),
        )
        inner = TensorProductMaps(inner_left, linear_map(identity_3, RAT))
        outer = TensorProductMaps(outer_left, linear_map(identity_3, RAT))
        composed = ComposeTensorMaps(outer, inner)
        inferred = infer(composed)
        self.assertIsInstance(inferred, TensorLinearMapType)
        self.assertIsInstance(inferred.left, TensorLinearMapType)
        self.assertEqual(
            evaluate(composed).matrix,
            evaluate(outer).matrix @ evaluate(inner).matrix,
        )

    def test_recursive_typed_tensor_vectors_and_application(self):
        a = LinearMap(Matrix(((Q(1), Q(2)), (Q(0), Q(1)))))
        b = LinearMap(Matrix(((Q(3),), (Q(4),))))
        c = LinearMap(Matrix(((Q(2),),)))
        map_term = TensorProductMaps(
            TensorProductMaps(linear_map(a, RAT), linear_map(b, RAT)),
            linear_map(c, RAT),
        )
        vector_term = TensorProductVectors(
            TensorProductVectors(
                vector(Vector((Q(1), Q(2))), RAT),
                vector(Vector((Q(3),)), RAT),
            ),
            vector(Vector((Q(5),)), RAT),
        )
        application = ApplyTensorMap(map_term, vector_term)
        inferred = infer(application)
        self.assertEqual(
            inferred,
            TensorVectorType(
                TensorVectorType(VectorType(2, RAT), VectorType(2, RAT)),
                VectorType(1, RAT),
            ),
        )
        self.assertEqual(
            evaluate(application),
            evaluate(map_term).apply(evaluate(vector_term)),
        )




class TensorUnitRuntimeTests(unittest.TestCase):
    def test_unit_is_not_an_arbitrary_one_dimensional_vector_space(self):
        unit_term = tensor_unit(RAT)
        ordinary_line = vector(Vector((Q(1),)), RAT)
        self.assertEqual(infer(unit_term), TensorUnitType(RAT))
        self.assertEqual(infer(ordinary_line), VectorType(1, RAT))
        self.assertNotEqual(infer(unit_term), infer(ordinary_line))
        self.assertIsInstance(evaluate(unit_term), TensorUnitValue)

    def test_tensor_unit_has_exact_canonical_basis_in_both_fields(self):
        q_unit = evaluate(tensor_unit(RAT))
        qi_unit = evaluate(tensor_unit(GAUSSIAN_RAT))
        self.assertEqual(q_unit, TensorUnitValue(Q(1)))
        self.assertEqual(qi_unit, TensorUnitValue(QI(1, 0)))
        with self.assertRaisesRegex(ValueError, "exact scalar one"):
            TensorUnitValue(Q(0))
        with self.assertRaisesRegex(ValueError, "exact scalar one"):
            TensorUnitValue(QI(0, 1))

    def test_unit_shape_is_a_distinguished_leaf(self):
        self.assertEqual(TensorUnitShape(), UNIT_SHAPE)
        self.assertEqual(TensorUnitShape().dimension, 1)
        self.assertNotEqual(UNIT_SHAPE, 1)

    def test_left_unitor_removes_unit_factor_without_changing_coordinates(self):
        unit = evaluate(tensor_unit(RAT))
        value = Vector((Q(2), Q(3), Q(5)))
        tensor = TensorVector.from_factors(unit, value)
        unitor = TensorSpaceMap.left_unitor(3)
        self.assertEqual(tensor.shape, TensorShape(UNIT_SHAPE, 3))
        self.assertEqual(unitor.apply(tensor), value)
        self.assertEqual(unitor.index_map, (0, 1, 2))

    def test_right_unitor_removes_unit_factor_without_changing_coordinates(self):
        unit = evaluate(tensor_unit(RAT))
        value = Vector((Q(2), Q(3), Q(5)))
        tensor = TensorVector.from_factors(value, unit)
        unitor = TensorSpaceMap.right_unitor(3)
        self.assertEqual(tensor.shape, TensorShape(3, UNIT_SHAPE))
        self.assertEqual(unitor.apply(tensor), value)
        self.assertEqual(unitor.index_map, (0, 1, 2))

    def test_left_and_right_unitor_inverses(self):
        for unitor in (
            TensorSpaceMap.left_unitor(TensorShape(2, 3)),
            TensorSpaceMap.right_unitor(TensorShape(2, 3)),
        ):
            self.assertEqual(
                unitor.inverse().compose(unitor),
                TensorSpaceMap.identity(unitor.domain_shape),
            )
            self.assertEqual(
                unitor.compose(unitor.inverse()),
                TensorSpaceMap.identity(unitor.codomain_shape),
            )

    def test_left_unitor_naturality_for_rectangular_linear_map(self):
        linear = LinearMap(Matrix((
            (Q(1), Q(2)),
            (Q(0), Q(1)),
            (Q(3), Q(4)),
        )))
        identity_unit = Matrix.identity(1, Q(1))
        lambda_domain = TensorSpaceMap.left_unitor(2).matrix(Q(1))
        lambda_codomain = TensorSpaceMap.left_unitor(3).matrix(Q(1))
        lhs = lambda_codomain @ (identity_unit.kronecker(linear.matrix))
        rhs = linear.matrix @ lambda_domain
        self.assertEqual(lhs, rhs)

    def test_right_unitor_naturality_for_rectangular_linear_map(self):
        linear = LinearMap(Matrix((
            (Q(1), Q(2)),
            (Q(0), Q(1)),
            (Q(3), Q(4)),
        )))
        identity_unit = Matrix.identity(1, Q(1))
        rho_domain = TensorSpaceMap.right_unitor(2).matrix(Q(1))
        rho_codomain = TensorSpaceMap.right_unitor(3).matrix(Q(1))
        lhs = rho_codomain @ (linear.matrix.kronecker(identity_unit))
        rhs = linear.matrix @ rho_domain
        self.assertEqual(lhs, rhs)

    def test_triangle_identity(self):
        unit = UNIT_SHAPE
        identity_left = TensorSpaceMap.identity(2)
        identity_right = TensorSpaceMap.identity(3)
        associator = TensorSpaceMap.associator(2, unit, 3)

        left_path = TensorSpaceMap.right_unitor(2).tensor(identity_right)
        right_path = identity_left.tensor(TensorSpaceMap.left_unitor(3)).compose(
            associator
        )
        self.assertEqual(left_path.domain_shape, right_path.domain_shape)
        self.assertEqual(left_path.codomain_shape, right_path.codomain_shape)
        self.assertEqual(left_path.index_map, right_path.index_map)
        self.assertEqual(left_path, right_path)

    def test_unitor_of_the_tensor_unit(self):
        unit_value = evaluate(tensor_unit(RAT))
        unit_tensor = TensorVector.from_factors(unit_value, unit_value)
        left = TensorSpaceMap.left_unitor(UNIT_SHAPE)
        right = TensorSpaceMap.right_unitor(UNIT_SHAPE)
        self.assertEqual(left.apply(unit_tensor), unit_value)
        self.assertEqual(right.apply(unit_tensor), unit_value)


class TensorUnitTypedIRTests(unittest.TestCase):
    def test_typed_left_unitor_application_returns_original_space_type(self):
        source_vector = vector(Vector((Q(2), Q(3), Q(5))), RAT)
        unit = tensor_unit(RAT)
        source = TensorProductVectors(unit, source_vector)
        apply = ApplyTensorSpaceMap(tensor_left_unitor(VectorType(3, RAT)), source)
        self.assertEqual(infer(apply), VectorType(3, RAT))
        self.assertEqual(evaluate(apply), Vector((Q(2), Q(3), Q(5))))

    def test_typed_right_unitor_application_returns_original_space_type(self):
        source_vector = vector(Vector((Q(2), Q(3), Q(5))), RAT)
        unit = tensor_unit(RAT)
        source = TensorProductVectors(source_vector, unit)
        apply = ApplyTensorSpaceMap(tensor_right_unitor(VectorType(3, RAT)), source)
        self.assertEqual(infer(apply), VectorType(3, RAT))
        self.assertEqual(evaluate(apply), Vector((Q(2), Q(3), Q(5))))

    def test_unit_type_rejects_an_ordinary_line_as_its_value(self):
        false_unit = Const(Vector((Q(1),)), TensorUnitType(RAT))
        with self.assertRaises(TypeCheckError):
            infer(false_unit)

    def test_one_dimensional_vector_cannot_replace_unit_in_unitor_domain(self):
        source = TensorProductVectors(
            vector(Vector((Q(1),)), RAT),
            vector(Vector((Q(2), Q(3))), RAT),
        )
        unitor = tensor_left_unitor(VectorType(2, RAT))
        with self.assertRaisesRegex(TypeCheckError, "domain does not match"):
            infer(ApplyTensorSpaceMap(unitor, source))

    def test_tensor_unit_scalar_field_is_checked_in_tensor_product(self):
        q_unit = tensor_unit(RAT)
        qi_vector = vector(Vector((QI(1, 0),)), GAUSSIAN_RAT)
        with self.assertRaisesRegex(TypeCheckError, "same scalar field"):
            infer(TensorProductVectors(q_unit, qi_vector))

    def test_gaussian_left_and_right_unitors_preserve_exact_entries(self):
        value = Vector((QI(1, 2), QI(-3, 4)))
        unit = evaluate(tensor_unit(GAUSSIAN_RAT))
        left = TensorSpaceMap.left_unitor(2).apply(TensorVector.from_factors(unit, value))
        right = TensorSpaceMap.right_unitor(2).apply(TensorVector.from_factors(value, unit))
        self.assertEqual(left, value)
        self.assertEqual(right, value)

    def test_unitors_preserve_nested_factor_tree(self):
        nested_type = TensorVectorType(VectorType(2, RAT), VectorType(3, RAT))
        for unit_map in (
            evaluate(tensor_left_unitor(nested_type)),
            evaluate(tensor_right_unitor(nested_type)),
        ):
            self.assertEqual(unit_map.dimension, 6)
            self.assertEqual(unit_map.index_map, tuple(range(6)))


if __name__ == "__main__":
    unittest.main()
