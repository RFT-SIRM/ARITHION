import hashlib
import inspect
import json
import random
import sys
import unittest
from fractions import Fraction

from arithion.core.proof_kernel_v2 import (
    MAX_INTEGER_DIGITS, Assume, CongrAdd, CongrMul, CongrNeg, Equality,
    Normalize, ProofContext, QAdd, QConst, QMul, QNeg, QVar, Rational,
    Refl, Symm, Trans, check_proof,
)
from arithion.core.proof_object_v2 import (
    KERNEL_ID, MAX_PROOF_BYTES, ProofObjectError, dumps_proof, loads_proof,
)
from arithion.core.independent_proof_verifier_v2 import (
    IndependentVerificationError, verify_proof_bytes,
)
import arithion.core.independent_proof_verifier_v2 as independent_module


def q(n, d=1):
    value = Fraction(n, d)
    return QConst(Rational(value.numerator, value.denominator))


def canonical(body):
    body_bytes = json.dumps(
        body, ensure_ascii=False, allow_nan=False,
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    document = dict(body)
    document["sha256"] = hashlib.sha256(body_bytes).hexdigest()
    return json.dumps(
        document, ensure_ascii=False, allow_nan=False,
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")


def expression_key(expression):
    if type(expression) is QConst:
        return ("q", expression.value.numerator, expression.value.denominator)
    if type(expression) is QVar:
        return ("var", expression.index)
    if type(expression) is QAdd:
        return ("add", expression_key(expression.left), expression_key(expression.right))
    if type(expression) is QMul:
        return ("mul", expression_key(expression.left), expression_key(expression.right))
    if type(expression) is QNeg:
        return ("neg", expression_key(expression.value))
    raise AssertionError(f"unexpected expression node: {type(expression).__name__}")


def sample():
    context = ProofContext(
        ("x", "y"),
        (Equality(QVar(0), QVar(1)), Equality(QVar(1), q(3))),
    )
    proof = Trans(Assume(0), Assume(1))
    return context, proof


class IndependentVerifierV2Tests(unittest.TestCase):
    def test_module_is_independent_of_primary_v2_implementation(self):
        source = inspect.getsource(independent_module)
        self.assertNotIn("proof_kernel_v2", source)
        self.assertNotIn("proof_object_v2", source)
        self.assertIn("from fractions import Fraction", source)

    def test_context_is_preserved_and_matches_primary_codec(self):
        context, proof = sample()
        raw = dumps_proof(context, proof)
        independent = verify_proof_bytes(raw)
        primary = loads_proof(raw)
        self.assertEqual(independent.variables, context.variables)
        self.assertEqual(
            independent.assumptions,
            tuple((expression_key(a.left), expression_key(a.right)) for a in context.assumptions),
        )
        self.assertEqual(independent.left, expression_key(primary.statement.left))
        self.assertEqual(independent.right, expression_key(primary.statement.right))
        self.assertEqual(independent.kernel, KERNEL_ID)
        self.assertEqual(independent.digest_sha256, primary.digest_sha256)
        self.assertTrue(independent.is_conditional)

    def test_all_v02_proof_rules_match_both_implementations(self):
        p = Normalize(q(2), QAdd(q(1), q(1)), Rational(2))
        p2 = Normalize(QAdd(q(1), q(1)), QMul(q(1), q(2)), Rational(2))
        x = QVar(0)
        context = ProofContext(("x",), (Equality(x, q(2)),))
        proofs = (
            (ProofContext(), Refl(q(7))),
            (ProofContext(), p),
            (ProofContext(), Symm(p)),
            (ProofContext(), Trans(p, p2)),
            (ProofContext(), CongrAdd(p, Refl(q(3)))),
            (ProofContext(), CongrMul(p, Refl(q(5)))),
            (ProofContext(), CongrNeg(p)),
            (context, Assume(0)),
        )
        for item_context, proof in proofs:
            raw = dumps_proof(item_context, proof)
            independent = verify_proof_bytes(raw)
            primary = loads_proof(raw)
            with self.subTest(rule=type(proof).__name__):
                self.assertEqual(independent.left, expression_key(primary.statement.left))
                self.assertEqual(independent.right, expression_key(primary.statement.right))
                self.assertEqual(independent.digest_sha256, primary.digest_sha256)

    def test_deterministic_generated_conditional_context_corpus(self):
        rng = random.Random(20261223)
        for index in range(160):
            numerator = rng.randint(-1000, 1000)
            denominator = rng.randint(1, 97)
            constant = q(numerator, denominator)
            variables = ("x", "y")
            assumptions = (
                Equality(QVar(0), QVar(1)),
                Equality(QVar(1), constant),
            )
            context = ProofContext(variables, assumptions)
            proof = Trans(Assume(0), Assume(1))
            raw = dumps_proof(context, proof)
            primary = loads_proof(raw)
            independent = verify_proof_bytes(raw)
            with self.subTest(index=index):
                self.assertEqual(independent.left, expression_key(primary.statement.left))
                self.assertEqual(independent.right, expression_key(primary.statement.right))
                self.assertEqual(independent.variables, variables)
                self.assertEqual(independent.assumptions[1][1], expression_key(constant))

    def test_deterministic_fraction_differential_corpus(self):
        rng = random.Random(20261224)

        def build(depth):
            if depth == 0 or rng.random() < 0.3:
                value = Fraction(rng.randint(-50, 50), rng.randint(1, 31))
                return q(value.numerator, value.denominator), value
            op = rng.choice(("add", "mul", "neg"))
            if op == "neg":
                child, value = build(depth - 1)
                return QNeg(child), -value
            left, lv = build(depth - 1)
            right, rv = build(depth - 1)
            if op == "add":
                return QAdd(left, right), lv + rv
            return QMul(left, right), lv * rv

        for index in range(160):
            left, value = build(4)
            right = q(value.numerator, value.denominator)
            proof = Normalize(left, right, Rational(value.numerator, value.denominator))
            raw = dumps_proof(ProofContext(), proof)
            primary = loads_proof(raw)
            independent = verify_proof_bytes(raw)
            with self.subTest(index=index):
                self.assertEqual(independent.left, expression_key(primary.statement.left))
                self.assertEqual(independent.right, expression_key(primary.statement.right))

    def test_decimal_parsers_ignore_process_integer_string_limit(self):
        if not hasattr(sys, "set_int_max_str_digits"):
            self.skipTest("runtime has no configurable integer string limit")
        value = 10**999 + 41
        raw = dumps_proof(ProofContext(), Refl(q(value)))
        previous = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            self.assertEqual(verify_proof_bytes(raw).left, ("q", value, 1))
            self.assertEqual(loads_proof(raw).statement.left, q(value))
        finally:
            sys.set_int_max_str_digits(previous)

    def test_primary_and_independent_reject_same_negative_corpus(self):
        context, proof = sample()
        valid = json.loads(dumps_proof(context, proof))
        invalid = []

        changed = json.loads(json.dumps(valid))
        changed["format"] = "other-format"
        invalid.append(("format", changed))

        changed = json.loads(json.dumps(valid))
        changed["version"] = 1
        invalid.append(("version", changed))

        changed = json.loads(json.dumps(valid))
        changed["kernel"] = "other-kernel"
        invalid.append(("kernel", changed))

        changed = json.loads(json.dumps(valid))
        changed["context"]["variables"] = ["y", "x"]
        invalid.append(("unsorted-variables", changed))

        changed = json.loads(json.dumps(valid))
        changed["context"]["assumptions"][0]["left"]["index"] = 8
        invalid.append(("variable-index", changed))

        changed = json.loads(json.dumps(valid))
        changed["proof"] = {"tag": "assume", "index": 8}
        invalid.append(("assumption-index", changed))

        changed = json.loads(json.dumps(valid))
        changed["proof"] = {"tag": "execute", "source": "forbidden"}
        invalid.append(("unknown-rule", changed))

        changed = json.loads(json.dumps(valid))
        changed["unexpected"] = True
        invalid.append(("unknown-field", changed))

        changed = json.loads(json.dumps(valid))
        changed["statement"]["left"] = {
            "tag": "q-const",
            "value": {"tag": "q", "numerator": "2", "denominator": "1"},
        }
        invalid.append(("statement-mismatch", changed))

        changed = json.loads(json.dumps(valid))
        changed["context"]["assumptions"][0]["right"] = {
            "tag": "q-const",
            "value": {"tag": "q", "numerator": "3", "denominator": "1"},
        }
        invalid.append(("context-mismatch", changed))

        for label, body in invalid:
            raw = canonical(body)
            with self.subTest(case=label):
                with self.assertRaises(ProofObjectError):
                    loads_proof(raw)
                with self.assertRaises(IndependentVerificationError):
                    verify_proof_bytes(raw)

    def test_both_reject_variable_normalization_and_false_closed_normalization(self):
        body = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": ["x"], "assumptions": []},
            "statement": {"tag": "q-equality", "left": {"tag": "q-var", "index": 0}, "right": {"tag": "q-var", "index": 0}},
            "proof": {
                "tag": "normalize",
                "left": {"tag": "q-var", "index": 0},
                "right": {"tag": "q-var", "index": 0},
                "normal_form": {"tag": "q", "numerator": "0", "denominator": "1"},
            },
        }
        false_body = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {
                "tag": "q-equality",
                "left": {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}},
                "right": {"tag": "q-const", "value": {"tag": "q", "numerator": "9", "denominator": "1"}},
            },
            "proof": {
                "tag": "normalize",
                "left": {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}},
                "right": {"tag": "q-const", "value": {"tag": "q", "numerator": "9", "denominator": "1"}},
                "normal_form": {"tag": "q", "numerator": "1", "denominator": "1"},
            },
        }
        for candidate in (body, false_body):
            raw = canonical(candidate)
            with self.assertRaises(ProofObjectError):
                loads_proof(raw)
            with self.assertRaises(IndependentVerificationError):
                verify_proof_bytes(raw)

    def test_both_reject_duplicate_keys_floats_and_noncanonical_utf8(self):
        raw = dumps_proof(ProofContext(), Refl(q(1)))
        duplicate = raw.replace(b'"format":', b'"format":"arithion-proof-object","format":', 1)
        floating = raw.replace(b'"version":2', b'"version":2.0')
        for candidate in (duplicate, floating, b" " + raw, b'{"format":"\\ud800"}'):
            with self.subTest(candidate=candidate[:40]):
                with self.assertRaises(ProofObjectError):
                    loads_proof(candidate)
                with self.assertRaises(IndependentVerificationError):
                    verify_proof_bytes(candidate)

    def test_both_reject_intermediate_rational_growth(self):
        large = "1" + "0" * (MAX_INTEGER_DIGITS - 1)
        atom = {"tag": "q-const", "value": {"tag": "q", "numerator": large, "denominator": "1"}}
        product = {"tag": "q-mul", "left": atom, "right": atom}
        body = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {"tag": "q-equality", "left": product, "right": product},
            "proof": {
                "tag": "normalize", "left": product, "right": product,
                "normal_form": {"tag": "q", "numerator": "0", "denominator": "1"},
            },
        }
        raw = canonical(body)
        with self.assertRaises(ProofObjectError):
            loads_proof(raw)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(raw)

    def test_both_reject_transitivity_middle_mismatch(self):
        atom = lambda n: {"tag": "q-const", "value": {"tag": "q", "numerator": str(n), "denominator": "1"}}
        body = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {"tag": "q-equality", "left": atom(1), "right": atom(2)},
            "proof": {
                "tag": "trans",
                "first": {"tag": "refl", "expression": atom(1)},
                "second": {"tag": "refl", "expression": atom(2)},
            },
        }
        raw = canonical(body)
        with self.assertRaises(ProofObjectError):
            loads_proof(raw)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(raw)

    def test_both_enforce_depth_node_variable_and_decimal_limits(self):
        atom = {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}}
        nested = atom
        for _ in range(100):
            nested = {"tag": "q-neg", "value": nested}
        deep = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {"tag": "q-equality", "left": nested, "right": nested},
            "proof": {"tag": "refl", "expression": nested},
        }
        raw = canonical(deep)
        with self.assertRaises(ProofObjectError):
            loads_proof(raw)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(raw)

        equality = {"tag": "q-equality", "left": atom, "right": atom}
        node_heavy = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": [equality] * 10_001},
            "statement": {"tag": "q-equality", "left": atom, "right": atom},
            "proof": {"tag": "refl", "expression": atom},
        }
        raw = canonical(node_heavy)
        self.assertLess(len(raw), MAX_PROOF_BYTES)
        with self.assertRaisesRegex(ProofObjectError, "node budget"):
            loads_proof(raw)
        with self.assertRaisesRegex(IndependentVerificationError, "node budget"):
            verify_proof_bytes(raw)

        too_many_variables = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [f"v{i:04d}" for i in range(4_097)], "assumptions": []},
            "statement": {"tag": "q-equality", "left": atom, "right": atom},
            "proof": {"tag": "refl", "expression": atom},
        }
        raw = canonical(too_many_variables)
        with self.assertRaises(ProofObjectError):
            loads_proof(raw)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(raw)

        over_digits = "1" * (MAX_INTEGER_DIGITS + 1)
        bad_integer = {
            "format": "arithion-proof-object", "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {
                "tag": "q-equality",
                "left": {"tag": "q-const", "value": {"tag": "q", "numerator": over_digits, "denominator": "1"}},
                "right": atom,
            },
            "proof": {"tag": "refl", "expression": atom},
        }
        raw = canonical(bad_integer)
        with self.assertRaises(ProofObjectError):
            loads_proof(raw)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(raw)

    def test_resource_limits_and_invalid_inputs(self):
        with self.assertRaises(ProofObjectError):
            loads_proof(b" " * (MAX_PROOF_BYTES + 1))
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(b" " * (MAX_PROOF_BYTES + 1))
        for candidate in (123, object()):
            with self.assertRaises(IndependentVerificationError):
                verify_proof_bytes(candidate)


if __name__ == "__main__":
    unittest.main()
