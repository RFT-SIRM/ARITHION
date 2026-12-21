"""Tests for the first-class, non-recursive function core."""
from fractions import Fraction as Q
import json
import unittest

from arithion.core import (
    Add, ApplyFunction, Binding, BOOL, Const, Equal, FunctionType, Lambda, Let,
    RAT, SerializationError, TypeCheckError, Var, dumps_term, loads_term,
    dumps_type, loads_type, dumps_value, evaluate, infer, rational,
)
from arithion.core.environment import Closure


class FunctionTypingTests(unittest.TestCase):
    def test_identity_lambda_and_call(self):
        identity = Lambda("x", RAT, Var("x"))
        self.assertEqual(infer(identity), FunctionType(RAT, RAT))
        self.assertEqual(evaluate(ApplyFunction(identity, rational(7))), Q(7))

    def test_function_domain_and_codomain_are_exact(self):
        higher_order = Lambda("f", FunctionType(RAT, RAT), ApplyFunction(Var("f"), rational(5)))
        identity = Lambda("x", RAT, Var("x"))
        self.assertEqual(infer(higher_order), FunctionType(FunctionType(RAT, RAT), RAT))
        self.assertEqual(evaluate(ApplyFunction(higher_order, identity)), Q(5))

    def test_argument_type_mismatch_is_rejected(self):
        with self.assertRaisesRegex(TypeCheckError, "does not match domain"):
            infer(ApplyFunction(Lambda("x", RAT, Var("x")), Const(True, BOOL)))

    def test_applying_non_function_is_rejected(self):
        with self.assertRaisesRegex(TypeCheckError, "requires a function-typed"):
            infer(ApplyFunction(rational(1), rational(2)))

    def test_function_extensional_equality_is_not_defined(self):
        identity = Lambda("x", RAT, Var("x"))
        with self.assertRaisesRegex(TypeCheckError, "function extensional equality"):
            infer(Equal(identity, identity))

    def test_lambda_parameter_shadows_outer_binding_without_capture(self):
        identity = Lambda("x", RAT, Var("x"))
        closure = evaluate(identity, {"x": Binding(RAT, Q(99))})
        self.assertIsInstance(closure, Closure)
        self.assertEqual(closure.captured, ())
        apply = ApplyFunction(Var("f"), rational(4))
        self.assertEqual(
            evaluate(apply, {"f": Binding(FunctionType(RAT, RAT), closure),
                             "x": Binding(RAT, Q(100))}),
            Q(4),
        )

    def test_let_can_store_and_call_a_function(self):
        term = Let(
            "increment", Lambda("x", RAT, Add(Var("x"), rational(1))),
            ApplyFunction(Var("increment"), rational(9)),
        )
        self.assertEqual(infer(term), RAT)
        self.assertEqual(evaluate(term), Q(10))


class ClosureSemanticsTests(unittest.TestCase):
    def test_closure_captures_only_free_variables_and_ignores_later_shadowing(self):
        initial = {"offset": Binding(RAT, Q(10)), "unused": Binding(RAT, Q(500))}
        closure = evaluate(Lambda("x", RAT, Add(Var("offset"), Var("x"))), initial)
        self.assertEqual(tuple(name for name, _ in closure.captured), ("offset",))
        later_scope = {
            "f": Binding(closure.function_type, closure),
            "offset": Binding(RAT, Q(1000)),
        }
        self.assertEqual(evaluate(ApplyFunction(Var("f"), rational(2)), later_scope), Q(12))
        self.assertEqual(initial["offset"].value, Q(10))

    def test_nested_closures_capture_enclosing_lambda_parameter(self):
        curried = Lambda("x", RAT, Lambda("y", RAT, Add(Var("x"), Var("y"))))
        result = ApplyFunction(ApplyFunction(curried, rational(3)), rational(4))
        self.assertEqual(infer(result), RAT)
        self.assertEqual(evaluate(result), Q(7))

    def test_closure_environment_is_an_immutable_snapshot(self):
        source = {"x": Binding(RAT, Q(8))}
        closure = evaluate(Lambda("y", RAT, Add(Var("x"), Var("y"))), source)
        source["x"] = Binding(RAT, Q(80))
        call = ApplyFunction(Var("f"), rational(2))
        self.assertEqual(
            evaluate(call, {"f": Binding(closure.function_type, closure)}),
            Q(10),
        )

    def test_closure_rejects_a_non_term_body(self):
        with self.assertRaisesRegex(TypeError, "closure body must be an Arithion term"):
            Closure("x", RAT, object(), FunctionType(RAT, RAT), ())

    def test_runtime_function_type_checks_body_and_exact_capture_set(self):
        wrong_codomain = Closure(
            "x", RAT, Var("x"), FunctionType(RAT, BOOL), ()
        )
        with self.assertRaisesRegex(TypeCheckError, "constant value does not inhabit"):
            infer(Const(wrong_codomain, FunctionType(RAT, BOOL)))

        extra_capture = Closure(
            "x", RAT, Var("x"), FunctionType(RAT, RAT),
            (("unused", Binding(RAT, Q(1))),),
        )
        with self.assertRaisesRegex(TypeCheckError, "constant value does not inhabit"):
            infer(Const(extra_capture, FunctionType(RAT, RAT)))

    def test_nonrecursive_scope_cannot_reference_its_own_rhs_name(self):
        with self.assertRaisesRegex(TypeCheckError, "unbound variable 'f'"):
            infer(Let("f", Var("f"), Lambda("x", RAT, Var("x"))))


class FunctionSerializationTests(unittest.TestCase):
    @staticmethod
    def _document(kind, version, payload):
        return json.dumps(
            {"format": "arithion-core", "kind": kind, "payload": payload, "version": version},
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")

    def test_function_type_uses_type_v2_and_round_trips(self):
        function_type = FunctionType(RAT, FunctionType(RAT, RAT))
        data = dumps_type(function_type)
        self.assertIn(b'"version":2', data)
        self.assertEqual(loads_type(data), function_type)

    def test_function_type_v1_is_rejected_and_type_v2_requires_function_tag(self):
        tag = {"tag": "function", "domain": {"tag": "rat"}, "codomain": {"tag": "rat"}}
        with self.assertRaisesRegex(SerializationError, "requires type serialization version 2"):
            loads_type(self._document("type", 1, tag))
        with self.assertRaisesRegex(SerializationError, "version does not match"):
            loads_type(self._document("type", 2, {"tag": "rat"}))

    def test_closed_lambda_round_trip_uses_term_v3(self):
        lambda_term = Lambda("x", RAT, Var("x"))
        data = dumps_term(lambda_term)
        self.assertIn(b'"version":3', data)
        self.assertEqual(loads_term(data), lambda_term)
        self.assertEqual(infer(loads_term(data)), FunctionType(RAT, RAT))

    def test_term_versions_require_matching_function_tags(self):
        v2_lambda = self._document("term", 2, {
            "tag": "lambda", "parameter": "x",
            "parameter_type": {"tag": "rat"}, "body": {"tag": "var", "name": "x"},
        })
        v3_no_function = self._document("term", 3, {
            "tag": "const", "type": {"tag": "rat"},
            "value": {"tag": "q", "numerator": "1", "denominator": "1"},
        })
        with self.assertRaisesRegex(SerializationError, "requires term serialization version 3"):
            loads_term(v2_lambda)
        with self.assertRaisesRegex(SerializationError, "version does not match"):
            loads_term(v3_no_function)

    def test_runtime_closures_are_not_serializable(self):
        closure = evaluate(Lambda("x", RAT, Var("x")))
        with self.assertRaisesRegex(SerializationError, "closures are not serializable"):
            dumps_value(closure, FunctionType(RAT, RAT))


if __name__ == "__main__":
    unittest.main()
