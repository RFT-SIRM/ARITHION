"""Regression tests for lexical variables and non-recursive local bindings."""
from fractions import Fraction as Q
import json
import unittest
from arithion.core import (
    Add, Binding, Let, RAT, TypeCheckError, Var,
    SerializationError, evaluate, infer, rational, dumps_term, loads_term,
)
class IdentifierAndContextTests(unittest.TestCase):
    def test_variable_type_is_resolved_from_context(self):
        self.assertEqual(infer(Add(Var("x"), rational(Q(2, 3))), {"x": RAT}), RAT)
    def test_unbound_variable_is_rejected(self):
        with self.assertRaisesRegex(TypeCheckError, "unbound variable 'x'"): infer(Var("x"))
    def test_identifiers_are_ascii_case_sensitive_and_bounded(self):
        for invalid in ("", "two words", "x-y", "é", "2x", "a" * 129):
            with self.subTest(name=invalid), self.assertRaises(ValueError): Var(invalid)
        with self.assertRaisesRegex(TypeCheckError, "unbound variable 'x'"): infer(Var("x"), {"X": RAT})
    def test_invalid_typing_context_is_rejected(self):
        with self.assertRaisesRegex(TypeCheckError, "typing-context identifier"): infer(Var("x"), {"bad name": RAT})
        with self.assertRaisesRegex(TypeCheckError, "not an Arithion Type"): infer(Var("x"), {"x": "Rat"})
class LetSemanticsTests(unittest.TestCase):
    def test_let_is_nonrecursive_and_rhs_uses_outer_scope(self):
        term = Let("x", Add(Var("x"), rational(1)), Var("x"))
        self.assertEqual(infer(term, {"x": RAT}), RAT)
        self.assertEqual(evaluate(term, {"x": Binding(RAT, Q(4))}), Q(5))
        with self.assertRaisesRegex(TypeCheckError, "unbound variable 'x'"): infer(Let("x", Var("x"), Var("x")))
    def test_let_supports_lexical_shadowing(self):
        term = Let("x", rational(2), Let("x", Add(Var("x"), rational(3)), Add(Var("x"), rational(1))))
        self.assertEqual(infer(term), RAT); self.assertEqual(evaluate(term), Q(6))
    def test_let_scope_does_not_leak_or_mutate_outer_environment(self):
        env = {"x": Binding(RAT, Q(99))}
        self.assertEqual(evaluate(Let("x", rational(7), Add(Var("x"), rational(1))), env), Q(8))
        self.assertEqual(env["x"].value, Q(99))
    def test_open_term_requires_a_well_typed_runtime_binding(self):
        term = Add(Var("x"), rational(Q(1, 2)))
        self.assertEqual(evaluate(term, {"x": Binding(RAT, Q(3, 2))}), Q(2))
        with self.assertRaisesRegex(TypeCheckError, "unbound variable"): evaluate(term)
        with self.assertRaises(TypeCheckError): evaluate(term, {"x": Binding(RAT, 3)})
    def test_runtime_environment_requires_typed_bindings_and_valid_names(self):
        with self.assertRaisesRegex(TypeError, "must be a Binding"): evaluate(Var("x"), {"x": Q(1)})
        with self.assertRaisesRegex(TypeError, "must be an Arithion Type"): Binding("Rat", Q(1))
        with self.assertRaisesRegex(TypeCheckError, "invalid runtime binding identifier"): evaluate(rational(1), {"bad name": Binding(RAT, Q(1))})
class BindingSerializationTests(unittest.TestCase):
    @staticmethod
    def doc(version, payload):
        return json.dumps({"format":"arithion-core","version":version,"kind":"term","payload":payload},sort_keys=True,separators=(",",":")).encode()
    def test_closed_let_round_trip_uses_term_v2(self):
        term=Let("x",rational(Q(2)),Add(Var("x"),rational(Q(3))))
        data=dumps_term(term); self.assertIn(b'"version":2',data)
        restored=loads_term(data); self.assertEqual(restored,term)
        self.assertEqual(evaluate(restored),Q(5)); self.assertEqual(infer(restored),RAT)
    def test_binding_free_terms_keep_the_v1_wire_format(self):
        term=rational(Q(7,9)); data=dumps_term(term)
        self.assertEqual(data,b'{"format":"arithion-core","kind":"term","payload":{"tag":"const","type":{"tag":"rat"},"value":{"denominator":"9","numerator":"7","tag":"q"}},"version":1}')
        self.assertEqual(loads_term(data),term)
    def test_open_terms_cannot_be_serialized_without_their_context(self):
        with self.assertRaises(SerializationError): dumps_term(Var("free"))
    def test_v1_rejects_new_binding_tags_and_v2_requires_them(self):
        v1=self.doc(1,{"tag":"var","name":"x"})
        v2=self.doc(2,{"tag":"const","type":{"tag":"rat"},"value":{"tag":"q","numerator":"1","denominator":"1"}})
        with self.assertRaisesRegex(SerializationError,"requires term serialization version 2"): loads_term(v1)
        with self.assertRaisesRegex(SerializationError,"version does not match"): loads_term(v2)
    def test_unknown_v2_tags_and_invalid_identifiers_are_rejected(self):
        unknown=self.doc(2,{"tag":"python-object","class":"x"}); bad=self.doc(2,{"tag":"var","name":"bad name"})
        with self.assertRaisesRegex(SerializationError,"unknown term tag"): loads_term(unknown)
        with self.assertRaises(SerializationError): loads_term(bad)
if __name__ == "__main__": unittest.main()
