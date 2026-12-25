"""Strict canonical serialization regression tests for Arithion v1."""

from fractions import Fraction as Q
import json
import sys
import unittest

from arithion.core import (
    Add, Adjoint, ApplyLinearMap, ApplyTensorMap, ApplyTensorSpaceMap,
    ComposeLinearMaps, ComposeTensorMaps, ComposeTensorSpaceMaps,
    Conjugate, Div, Equal, FiniteIndexType, Lambda, LinearMapType, MatrixType,
    Mul, PowInt, RAT, GAUSSIAN_RAT, ScaleTensorVector, ScaleVector,
    TensorLinearMapType, TensorSpaceMapType, TensorUnitType, TensorVectorType,
    VectorType, finite_index, gaussian, linear_map, matrix, rational,
    structural_tensor_map, TensorProductMaps, TensorProductVectors,
    Trace, Var, VectorIndex, BOOL, vector,
)
from arithion.core.serialization import (
    SerializationError, dumps_type, loads_type, dumps_value, loads_value,
    dumps_term, loads_term,
)
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import (
    TensorLinearMap, TensorShape, TensorSpaceMap, TensorUnitValue,
    TensorVector, UNIT_SHAPE,
)
from arithion.domains.vector import FiniteIndex, Vector


class CanonicalScalarAndTypeTests(unittest.TestCase):
    def test_type_fixture_is_byte_for_byte_stable(self):
        self.assertEqual(
            dumps_type(RAT),
            b'{"format":"arithion-core","kind":"type","payload":{"tag":"rat"},"version":1}',
        )
        self.assertEqual(loads_type(dumps_type(RAT)), RAT)

    def test_rational_value_fixture_is_byte_for_byte_stable(self):
        encoded = dumps_value(Q(1, 2), RAT)
        self.assertEqual(
            encoded,
            b'{"format":"arithion-core","kind":"value","payload":{"type":{"tag":"rat"},"value":{"denominator":"2","numerator":"1","tag":"q"}},"version":1}',
        )
        value, type_ = loads_value(encoded)
        self.assertEqual((value, type_), (Q(1, 2), RAT))

    def test_large_rational_round_trip_is_exact(self):
        value = Q(10**100 + 7, 10**80 + 9)
        restored, type_ = loads_value(dumps_value(value, RAT))
        self.assertEqual(restored, value)
        self.assertEqual(type_, RAT)

    def test_decimal_codec_ignores_process_integer_string_limit(self):
        if not hasattr(sys, "set_int_max_str_digits"):
            self.skipTest("runtime has no configurable integer string limit")
        value = Q(10**999 + 7, 10**997 + 3)
        expected = dumps_value(value, RAT)
        previous_limit = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            encoded = dumps_value(value, RAT)
            self.assertEqual(encoded, expected)
            self.assertEqual(loads_value(encoded), (value, RAT))
        finally:
            sys.set_int_max_str_digits(previous_limit)

    def test_decimal_codec_rejects_components_over_4096_digits(self):
        with self.assertRaisesRegex(SerializationError, "4096-digit limit"):
            dumps_value(Q(10**4096, 1), RAT)

    def test_gaussian_rational_round_trip_is_exact(self):
        value = QI(Q(2, 7), Q(-5, 11))
        restored, type_ = loads_value(dumps_value(value, GAUSSIAN_RAT))
        self.assertEqual(restored, value)
        self.assertEqual(type_, GAUSSIAN_RAT)

    def test_bool_and_finite_index_round_trip(self):
        self.assertEqual(loads_value(dumps_value(True, BOOL)), (True, BOOL))
        type_ = FiniteIndexType(7)
        value = FiniteIndex(6, 7)
        self.assertEqual(loads_value(dumps_value(value, type_)), (value, type_))

    def test_all_core_type_families_round_trip(self):
        v2 = VectorType(2, RAT)
        types = (
            BOOL, RAT, GAUSSIAN_RAT, FiniteIndexType(4),
            v2, MatrixType(2, 3, RAT),
            LinearMapType(v2, VectorType(3, RAT)),
            TensorUnitType(RAT),
            TensorVectorType(v2, VectorType(3, RAT)),
            TensorSpaceMapType(
                TensorVectorType(v2, VectorType(3, RAT)),
                TensorVectorType(VectorType(3, RAT), v2),
            ),
            TensorLinearMapType(
                LinearMapType(v2, v2),
                LinearMapType(VectorType(3, RAT), VectorType(3, RAT)),
            ),
            TensorVectorType(
                TensorUnitType(RAT),
                TensorVectorType(v2, VectorType(3, RAT)),
            ),
        )
        for type_ in types:
            with self.subTest(type_=type_):
                self.assertEqual(loads_type(dumps_type(type_)), type_)

    def test_tensor_unit_type_is_not_an_ordinary_one_dimensional_vector(self):
        unit = TensorUnitType(RAT)
        line = VectorType(1, RAT)
        self.assertNotEqual(loads_type(dumps_type(unit)), loads_type(dumps_type(line)))


class TypedRuntimeValueTests(unittest.TestCase):
    def test_vector_matrix_and_linear_map_values_round_trip(self):
        vtype = VectorType(2, RAT)
        value = Vector((Q(2, 3), Q(-5, 7)))
        self.assertEqual(loads_value(dumps_value(value, vtype)), (value, vtype))

        mtype = MatrixType(2, 2, RAT)
        mvalue = Matrix(((Q(1), Q(2)), (Q(3), Q(4))))
        self.assertEqual(loads_value(dumps_value(mvalue, mtype)), (mvalue, mtype))

        map_type = LinearMapType(vtype, vtype)
        map_value = LinearMap(mvalue)
        self.assertEqual(loads_value(dumps_value(map_value, map_type)), (map_value, map_type))

    def test_tensor_unit_and_nested_tensor_vector_round_trip(self):
        unit_type = TensorUnitType(RAT)
        unit = TensorUnitValue(Q(1))
        self.assertEqual(loads_value(dumps_value(unit, unit_type)), (unit, unit_type))

        nested_type = TensorVectorType(
            unit_type,
            TensorVectorType(VectorType(2, RAT), VectorType(3, RAT)),
        )
        nested = TensorVector(
            UNIT_SHAPE, TensorShape(2, 3), tuple(Q(i) for i in range(1, 7))
        )
        restored, restored_type = loads_value(dumps_value(nested, nested_type))
        self.assertEqual(restored, nested)
        self.assertEqual(restored.shape, TensorShape(UNIT_SHAPE, TensorShape(2, 3)))
        self.assertEqual(restored_type, nested_type)

    def test_tensor_space_map_round_trip_preserves_endpoints_and_permutation(self):
        domain = TensorVectorType(VectorType(2, RAT), VectorType(3, RAT))
        codomain = TensorVectorType(VectorType(3, RAT), VectorType(2, RAT))
        value = TensorSpaceMap.swap(2, 3)
        type_ = TensorSpaceMapType(domain, codomain)
        restored, restored_type = loads_value(dumps_value(value, type_))
        self.assertEqual(restored, value)
        self.assertEqual(restored_type, type_)
        self.assertEqual(restored.index_map, (0, 2, 4, 1, 3, 5))

    def test_recursive_tensor_linear_map_round_trip(self):
        v2, v3 = VectorType(2, RAT), VectorType(3, RAT)
        a = LinearMap(Matrix(((Q(1), Q(0)), (Q(0), Q(2)))))
        b = LinearMap(Matrix((
            (Q(1), Q(0), Q(0)),
            (Q(0), Q(1), Q(0)),
            (Q(0), Q(0), Q(3)),
        )))
        type_ = TensorLinearMapType(LinearMapType(v2, v2), LinearMapType(v3, v3))
        value = TensorLinearMap(a, b)
        restored, restored_type = loads_value(dumps_value(value, type_))
        self.assertEqual(restored, value)
        self.assertEqual(restored_type, type_)
        self.assertEqual(restored.matrix, value.matrix)


class TypedTermTests(unittest.TestCase):
    def _terms(self):
        v2 = vector(Vector((Q(2), Q(3))), RAT)
        w2 = vector(Vector((Q(5), Q(7))), RAT)
        m = matrix(Matrix(((Q(1), Q(0)), (Q(0), Q(2)))), RAT)
        f = linear_map(LinearMap(Matrix(((Q(1), Q(0)), (Q(0), Q(2))))), RAT)
        gaussian_matrix = matrix(
            Matrix(((QI(1, 1), QI(0)), (QI(0), QI(2, -1)))),
            GAUSSIAN_RAT,
        )
        tensor_v = TensorProductVectors(v2, w2)
        tensor_f = TensorProductMaps(f, f)
        tensor_type = TensorVectorType(VectorType(2, RAT), VectorType(2, RAT))
        swap_value = TensorSpaceMap.swap(2, 2)
        swap = structural_tensor_map(swap_value, tensor_type, tensor_type)
        inverse_swap = structural_tensor_map(swap_value.inverse(), tensor_type, tensor_type)
        return (
            rational(Q(1, 3)),
            Add(rational(Q(1, 3)), rational(Q(2, 3))),
            Mul(rational(3), rational(7)),
            Div(rational(Q(1, 3)), rational(Q(2, 5))),
            PowInt(rational(Q(2, 3)), -3),
            Equal(rational(1), rational(1)),
            Trace(m),
            Conjugate(gaussian(QI(2, 5))),
            Adjoint(gaussian_matrix),
            VectorIndex(v2, finite_index(FiniteIndex(1, 2))),
            ApplyLinearMap(f, v2),
            ComposeLinearMaps(f, f),
            ScaleVector(v2, rational(3)),
            tensor_v,
            tensor_f,
            ApplyTensorMap(tensor_f, tensor_v),
            ComposeTensorMaps(tensor_f, tensor_f),
            ScaleTensorVector(tensor_v, rational(2)),
            ApplyTensorSpaceMap(swap, tensor_v),
            ComposeTensorSpaceMaps(inverse_swap, swap),
        )

    def test_every_supported_term_constructor_round_trips_and_checks(self):
        for term in self._terms():
            with self.subTest(term=type(term).__name__):
                self.assertEqual(loads_term(dumps_term(term)), term)

    def test_term_encoding_is_deterministic(self):
        term = Add(rational(Q(1, 7)), rational(Q(2, 9)))
        self.assertEqual(dumps_term(term), dumps_term(term))
        self.assertEqual(loads_term(dumps_term(term)), term)

    def test_scalar_extension_terms_use_version_four_and_round_trip_with_functions(self):
        simple = Div(PowInt(rational(Q(2, 3)), -2), rational(Q(5, 7)))
        encoded = dumps_term(simple)
        self.assertEqual(json.loads(encoded)["version"], 4)
        self.assertEqual(loads_term(encoded), simple)

        functional = Lambda("x", RAT, Div(Var("x"), rational(3)))
        encoded_functional = dumps_term(functional)
        self.assertEqual(json.loads(encoded_functional)["version"], 4)
        self.assertEqual(loads_term(encoded_functional), functional)

    def test_scalar_extension_tags_are_rejected_by_legacy_term_versions(self):
        encoded = json.loads(dumps_term(Div(rational(1), rational(2))))
        encoded["version"] = 3
        legacy_document = json.dumps(
            encoded, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        with self.assertRaisesRegex(SerializationError, "requires term serialization version 4"):
            loads_term(legacy_document)

    def test_integer_power_serialization_rejects_noncanonical_exponents(self):
        encoded = json.loads(dumps_term(PowInt(rational(2), 3)))
        encoded["payload"]["exponent"] = 3
        malformed = json.dumps(
            encoded, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        with self.assertRaises(SerializationError):
            loads_term(malformed)

    def test_ill_typed_term_cannot_be_serialized(self):
        bad = Add(rational(1), gaussian(QI(1, 1)))
        with self.assertRaises(SerializationError):
            dumps_term(bad)


class StrictRejectionTests(unittest.TestCase):
    @staticmethod
    def _envelope(kind, payload):
        return json.dumps(
            {"format": "arithion-core", "version": 1, "kind": kind, "payload": payload},
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")

    def test_rejects_nonreduced_fraction(self):
        data = self._envelope("value", {
            "type": {"tag": "rat"},
            "value": {"tag": "q", "numerator": "2", "denominator": "4"},
        })
        with self.assertRaisesRegex(SerializationError, "not reduced"):
            loads_value(data)

    def test_rejects_zero_or_negative_denominator(self):
        for denominator in ("0", "-2"):
            data = self._envelope("value", {
                "type": {"tag": "rat"},
                "value": {"tag": "q", "numerator": "1", "denominator": denominator},
            })
            with self.subTest(denominator=denominator), self.assertRaises(SerializationError):
                loads_value(data)

    def test_rejects_float_duplicate_key_and_noncanonical_whitespace(self):
        cases = (
            (b'{"format":"arithion-core","kind":"value","payload":{"type":{"tag":"rat"},"value":1.25},"version":1}', loads_value),
            (b'{"format":"arithion-core","format":"arithion-core","kind":"type","payload":{"tag":"rat"},"version":1}', loads_type),
            (b'{ "format":"arithion-core","kind":"type","payload":{"tag":"rat"},"version":1}', loads_type),
        )
        for data, decoder in cases:
            with self.subTest(data=data), self.assertRaises(SerializationError):
                decoder(data)

    def test_rejects_unknown_tags_versions_and_fields(self):
        cases = (
            (self._envelope("type", {"tag": "python-object", "class": "builtins.object"})),
            (b'{"format":"arithion-core","kind":"type","payload":{"tag":"rat"},"version":2}'),
            (self._envelope("type", {"tag": "rat", "unexpected": True})),
        )
        for data in cases:
            with self.subTest(data=data), self.assertRaises(SerializationError):
                loads_type(data)

    def test_rejects_boolean_dimensions_and_malformed_tensor_trees(self):
        bool_dimension = self._envelope("type", {
            "tag": "vector", "size": True, "element": {"tag": "rat"},
        })
        malformed_tree = self._envelope("type", {
            "tag": "tensor-vector",
            "left": {"tag": "vector", "size": "2", "element": {"tag": "rat"}},
            "right": {"tag": "vector", "size": "0", "element": {"tag": "rat"}},
        })
        for data in (bool_dimension, malformed_tree):
            with self.subTest(data=data), self.assertRaises(SerializationError):
                loads_type(data)

    def test_rejects_nonbijective_structural_permutation(self):
        space = {
            "tag": "tensor-vector",
            "left": {"tag": "vector", "size": "2", "element": {"tag": "rat"}},
            "right": {"tag": "vector", "size": "2", "element": {"tag": "rat"}},
        }
        data = self._envelope("value", {
            "type": {"tag": "tensor-space-map", "domain": space, "codomain": space},
            "value": {
                "tag": "tensor-space-map-value",
                "domain_shape": {"tag": "tensor", "left": {"tag": "leaf", "size": "2"}, "right": {"tag": "leaf", "size": "2"}},
                "codomain_shape": {"tag": "tensor", "left": {"tag": "leaf", "size": "2"}, "right": {"tag": "leaf", "size": "2"}},
                "index_map": ["0", "0", "2", "3"],
            },
        })
        with self.assertRaises(SerializationError):
            loads_value(data)

    def test_rejects_type_value_shape_mismatch_on_encode(self):
        declared = TensorVectorType(VectorType(2, RAT), VectorType(3, RAT))
        wrong_value = TensorVector(3, 2, tuple(Q(i) for i in range(1, 7)))
        with self.assertRaises(SerializationError):
            dumps_value(wrong_value, declared)


if __name__ == "__main__":
    unittest.main()
