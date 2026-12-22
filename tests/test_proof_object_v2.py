import hashlib
import json
import sys
import unittest
from fractions import Fraction

from arithion.core.proof_kernel_v2 import (
    MAX_CHECK_NODES, MAX_INTEGER_DIGITS, Assume, CongrAdd, CongrMul, CongrNeg,
    Equality, Normalize, ProofContext, QAdd, QConst, QMul, QNeg, QVar,
    Rational, Refl, Symm, Trans,
)
from arithion.core.proof_object_v2 import (
    KERNEL_ID, MAX_PROOF_BYTES, PROOF_FORMAT, PROOF_VERSION,
    ProofObjectError, dumps_proof, loads_proof,
)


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


def sample():
    context = ProofContext(
        ("x", "y"),
        (Equality(QVar(0), QVar(1)), Equality(QVar(1), q(3))),
    )
    proof = Trans(Assume(0), Assume(1))
    return context, proof


class ProofObjectV2RoundTripTests(unittest.TestCase):
    def test_assumption_context_round_trip_and_conditional_status(self):
        context, proof = sample()
        raw = dumps_proof(context, proof)
        verified = loads_proof(raw)
        self.assertEqual(verified.context, context)
        self.assertEqual(verified.kernel_id, KERNEL_ID)
        self.assertTrue(verified.is_conditional)
        self.assertEqual(verified.statement, Equality(QVar(0), q(3)))

    def test_empty_context_round_trip_is_not_conditional(self):
        raw = dumps_proof(ProofContext(), Refl(q(7)))
        verified = loads_proof(raw)
        self.assertEqual(verified.context, ProofContext())
        self.assertFalse(verified.is_conditional)

    def test_all_primitive_rules_round_trip(self):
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
            with self.subTest(rule=type(proof).__name__):
                verified = loads_proof(dumps_proof(item_context, proof))
                self.assertEqual(verified.statement, __import__(
                    "arithion.core.proof_kernel_v2", fromlist=["check_proof"]
                ).check_proof(item_context, proof))
                self.assertEqual(verified.context, item_context)

    def test_document_is_canonical_and_deterministic(self):
        context, proof = sample()
        raw = dumps_proof(context, proof)
        self.assertEqual(raw, dumps_proof(context, proof))
        self.assertEqual(json.loads(raw)["format"], PROOF_FORMAT)
        self.assertEqual(json.loads(raw)["version"], PROOF_VERSION)
        self.assertEqual(json.loads(raw)["kernel"], KERNEL_ID)
        self.assertEqual(set(json.loads(raw)), {
            "format", "version", "kernel", "context", "statement", "proof", "sha256"
        })

    def test_digest_covers_the_complete_context(self):
        context, proof = sample()
        body = json.loads(dumps_proof(context, proof))
        original_digest = body["sha256"]
        body["context"]["assumptions"][0]["right"] = {
            "tag": "q-const", "value": {"tag": "q", "numerator": "4", "denominator": "1"}
        }
        self.assertNotEqual(
            hashlib.sha256(json.dumps(
                {k: v for k, v in body.items() if k != "sha256"},
                ensure_ascii=False, allow_nan=False,
                sort_keys=True, separators=(",", ":"),
            ).encode("utf-8")).hexdigest(),
            original_digest,
        )
        with self.assertRaisesRegex(ProofObjectError, "digest mismatch"):
            loads_proof(canonical_without_rehash(body))

    def test_decimal_codec_ignores_process_integer_string_limit(self):
        if not hasattr(sys, "set_int_max_str_digits"):
            self.skipTest("runtime has no configurable integer string limit")
        value = 10**999 + 37
        proof = Refl(q(value))
        expected = dumps_proof(ProofContext(), proof)
        previous = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            actual = dumps_proof(ProofContext(), proof)
            self.assertEqual(actual, expected)
            self.assertEqual(loads_proof(actual).statement.left, q(value))
        finally:
            sys.set_int_max_str_digits(previous)


def canonical_without_rehash(body):
    return json.dumps(
        body, ensure_ascii=False, allow_nan=False,
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")


class ProofObjectV2RejectionTests(unittest.TestCase):
    def _valid_body(self):
        context, proof = sample()
        return json.loads(dumps_proof(context, proof))

    def _body(self):
        document = self._valid_body()
        document.pop("sha256")
        return document

    def test_rejects_unknown_format_version_kernel_and_fields(self):
        cases = []
        body = self._body()
        body["format"] = "other"
        cases.append(body)
        body = self._body()
        body["version"] = 1
        cases.append(body)
        body = self._body()
        body["kernel"] = "arithion-q-equality/0.1"
        cases.append(body)
        body = self._body()
        body["unexpected"] = True
        cases.append(body)
        for body in cases:
            with self.subTest(body=body), self.assertRaises(ProofObjectError):
                loads_proof(canonical(body))

    def test_rejects_duplicate_keys_floats_noncanonical_bytes_and_v1(self):
        raw = dumps_proof(ProofContext(), Refl(q(1)))
        duplicate = raw.replace(b'"format":', b'"format":"arithion-proof-object","format":', 1)
        floating = raw.replace(b'"version":2', b'"version":2.0')
        for candidate in (duplicate, b" " + raw, floating):
            with self.subTest(candidate=candidate[:32]), self.assertRaises(ProofObjectError):
                loads_proof(candidate)

    def test_rejects_invalid_variable_tables(self):
        for variables in (["y", "x"], ["x", "x"], [""], ["a b"], ["é"], ["9x"], ["a" * 129]):
            with self.subTest(variables=variables):
                body = self._body()
                body["context"]["variables"] = variables
                with self.assertRaises(ProofObjectError):
                    loads_proof(canonical(body))

    def test_rejects_bad_variable_and_assumption_indices(self):
        for index in (-1, True, 2, 10**100):
            body = self._body()
            body["proof"] = {"tag": "assume", "index": index}
            with self.subTest(index=index), self.assertRaises(ProofObjectError):
                loads_proof(canonical(body))
        body = self._body()
        body["context"]["assumptions"][0]["left"] = {"tag": "q-var", "index": 2}
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))
        body = self._body()
        body["statement"]["left"] = {"tag": "q-var", "index": True}
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))

    def test_rejects_variable_normalization(self):
        body = self._body()
        body["proof"] = {
            "tag": "normalize",
            "left": {"tag": "q-var", "index": 0},
            "right": {"tag": "q-var", "index": 0},
            "normal_form": {"tag": "q", "numerator": "0", "denominator": "1"},
        }
        with self.assertRaisesRegex(ProofObjectError, "closed"):
            loads_proof(canonical(body))

    def test_rejects_statement_mismatch_even_with_recomputed_digest(self):
        body = self._body()
        body["statement"]["right"] = {
            "tag": "q-const",
            "value": {"tag": "q", "numerator": "99", "denominator": "1"},
        }
        with self.assertRaisesRegex(ProofObjectError, "does not match"):
            loads_proof(canonical(body))

    def test_rejects_malformed_assumptions_and_context_tampering(self):
        body = self._body()
        body["context"]["assumptions"][0]["extra"] = 1
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))
        original = self._valid_body()
        original["context"]["assumptions"][0]["right"] = {
            "tag": "q-const", "value": {"tag": "q", "numerator": "9", "denominator": "1"}
        }
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical_without_rehash(original))

    def test_rejects_false_normalization_and_bad_transitivity(self):
        body = {
            "format": PROOF_FORMAT,
            "version": 2,
            "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {"tag": "q-equality", "left": {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}}, "right": {"tag": "q-const", "value": {"tag": "q", "numerator": "2", "denominator": "1"}}},
            "proof": {
                "tag": "normalize",
                "left": {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}},
                "right": {"tag": "q-const", "value": {"tag": "q", "numerator": "2", "denominator": "1"}},
                "normal_form": {"tag": "q", "numerator": "1", "denominator": "1"},
            },
        }
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))
        body["proof"] = {
            "tag": "trans",
            "first": {"tag": "refl", "expression": {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}}},
            "second": {"tag": "refl", "expression": {"tag": "q-const", "value": {"tag": "q", "numerator": "2", "denominator": "1"}}},
        }
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))

    def test_rejects_rational_and_json_integer_edge_cases(self):
        raw = dumps_proof(ProofContext(), Refl(q(1)))
        for candidate in (
            b'{"format":"\\ud800"}',
            b'{"version":' + b"9" * 5000 + b"}",
        ):
            with self.assertRaises(ProofObjectError):
                loads_proof(candidate)
        body = self._body()
        body["statement"]["left"]["value"]["numerator"] = "02"
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))
        body = self._body()
        body["statement"]["left"]["value"]["denominator"] = "0"
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))

    def test_enforces_byte_depth_and_combined_node_budgets(self):
        with self.assertRaisesRegex(ProofObjectError, "byte limit"):
            loads_proof(b" " * (MAX_PROOF_BYTES + 1))
        nested = {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}}
        for _ in range(100):
            nested = {"tag": "q-neg", "value": nested}
        deep = {
            "format": PROOF_FORMAT, "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {"tag": "q-equality", "left": nested, "right": nested},
            "proof": {"tag": "refl", "expression": nested},
        }
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(deep))

        atom = {"tag": "q-const", "value": {"tag": "q", "numerator": "1", "denominator": "1"}}
        def balanced(depth):
            if depth == 0:
                return atom
            return {"tag": "q-add", "left": balanced(depth - 1), "right": balanced(depth - 1)}
        large = balanced(12)
        oversized = {
            "format": PROOF_FORMAT, "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {"tag": "q-equality", "left": large, "right": large},
            "proof": {"tag": "refl", "expression": large},
        }
        raw = canonical(oversized)
        self.assertLess(len(raw), MAX_PROOF_BYTES)
        with self.assertRaisesRegex(ProofObjectError, "node budget"):
            loads_proof(raw)

    def test_rejects_out_of_bound_intermediate_integer_growth(self):
        large = "1" + "0" * (MAX_INTEGER_DIGITS - 1)
        atom = {"tag": "q-const", "value": {"tag": "q", "numerator": large, "denominator": "1"}}
        product = {"tag": "q-mul", "left": atom, "right": atom}
        body = {
            "format": PROOF_FORMAT, "version": 2, "kernel": KERNEL_ID,
            "context": {"variables": [], "assumptions": []},
            "statement": {"tag": "q-equality", "left": product, "right": product},
            "proof": {
                "tag": "normalize", "left": product, "right": product,
                "normal_form": {"tag": "q", "numerator": "0", "denominator": "1"},
            },
        }
        with self.assertRaises(ProofObjectError):
            loads_proof(canonical(body))


if __name__ == "__main__":
    unittest.main()
