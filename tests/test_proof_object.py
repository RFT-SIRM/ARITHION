import hashlib
import json
import sys
import unittest

from arithion.core.proof_kernel import (
    CongrAdd, CongrMul, CongrNeg, Normalize, ProofCheckError, QAdd, QMul,
    Rational, Refl, Symm, Trans, check_proof,
)
from arithion.core.proof_object import (
    KERNEL_ID, MAX_PROOF_BYTES, PROOF_FORMAT, PROOF_VERSION,
    ProofObjectError, dumps_proof, loads_proof,
)


def q(n, d=1):
    from arithion.core.proof_kernel import QConst
    return QConst(Rational(n, d))


def canonical_document(body):
    encoded_body = json.dumps(
        body, ensure_ascii=False, allow_nan=False,
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    document = dict(body)
    document["sha256"] = hashlib.sha256(encoded_body).hexdigest()
    return json.dumps(
        document, ensure_ascii=False, allow_nan=False,
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")


class ProofObjectRoundTripTests(unittest.TestCase):
    def _proofs(self):
        p = Normalize(q(1), QAdd(q(0), q(1)), Rational(1))
        p2 = Normalize(QAdd(q(0), q(1)), QMul(q(1), q(1)), Rational(1))
        return (
            Refl(q(7)),
            p,
            Symm(p),
            Trans(p, p2),
            CongrAdd(p, Refl(q(3))),
            CongrMul(p, Refl(q(5))),
            CongrNeg(p),
        )

    def test_every_primitive_rule_round_trips(self):
        for proof in self._proofs():
            with self.subTest(rule=type(proof).__name__):
                verified = loads_proof(dumps_proof(proof))
                self.assertEqual(verified.statement, check_proof(proof))
                self.assertEqual(verified.kernel_id, KERNEL_ID)

    def test_normalization_document_round_trip(self):
        left = QAdd(q(1, 6), QMul(q(2, 3), q(3, 4)))
        right = q(2, 3)
        proof = Normalize(left, right, Rational(2, 3))
        verified = loads_proof(dumps_proof(proof))
        self.assertEqual(verified.statement, check_proof(proof))
        self.assertEqual(verified.statement.left, left)
        self.assertEqual(verified.statement.right, right)

    def test_nested_transitivity_and_congruence_round_trip(self):
        p = Normalize(q(2), QAdd(q(1), q(1)), Rational(2))
        qproof = Normalize(QAdd(q(1), q(1)), QMul(q(1), q(2)), Rational(2))
        proof = CongrNeg(Trans(p, qproof))
        self.assertEqual(loads_proof(dumps_proof(proof)).statement, check_proof(proof))

    def test_document_is_deterministic(self):
        proof = Normalize(q(4), QAdd(q(1), q(3)), Rational(4))
        self.assertEqual(dumps_proof(proof), dumps_proof(proof))

    def test_decimal_codec_ignores_process_integer_string_limit(self):
        if not hasattr(sys, "set_int_max_str_digits"):
            self.skipTest("runtime has no configurable integer string limit")
        proof = Refl(q(10**999 + 17))
        expected = dumps_proof(proof)
        previous_limit = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            encoded = dumps_proof(proof)
            self.assertEqual(encoded, expected)
            self.assertEqual(loads_proof(encoded).statement, check_proof(proof))
        finally:
            sys.set_int_max_str_digits(previous_limit)

    def test_envelope_has_format_version_kernel_statement_proof_and_digest(self):
        obj = json.loads(dumps_proof(Normalize(q(2), QAdd(q(1), q(1)), Rational(2))))
        self.assertEqual(obj["format"], PROOF_FORMAT)
        self.assertEqual(obj["version"], PROOF_VERSION)
        self.assertEqual(obj["kernel"], KERNEL_ID)
        self.assertEqual(obj["statement"]["tag"], "q-equality")
        self.assertEqual(obj["proof"]["tag"], "normalize")
        self.assertRegex(obj["sha256"], r"^[0-9a-f]{64}$")

    def test_digest_matches_canonical_body(self):
        document = dumps_proof(Normalize(q(2), QAdd(q(1), q(1)), Rational(2)))
        obj = json.loads(document)
        body = {key: value for key, value in obj.items() if key != "sha256"}
        expected = hashlib.sha256(json.dumps(
            body, ensure_ascii=False, allow_nan=False,
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")).hexdigest()
        self.assertEqual(obj["sha256"], expected)


class ProofObjectRejectionTests(unittest.TestCase):
    def _body(self):
        proof = Normalize(q(2), QAdd(q(1), q(1)), Rational(2))
        return {
            key: value for key, value in json.loads(dumps_proof(proof)).items()
            if key != "sha256"
        }

    def test_rejects_digest_corruption(self):
        obj = json.loads(dumps_proof(Normalize(q(2), QAdd(q(1), q(1)), Rational(2))))
        obj["statement"]["left"]["value"]["numerator"] = "3"
        encoded = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
        with self.assertRaisesRegex(ProofObjectError, "digest mismatch"):
            loads_proof(encoded)

    def test_rejects_statement_proof_mismatch_even_with_recomputed_digest(self):
        body = self._body()
        body["statement"]["left"] = {
            "tag": "q-const",
            "value": {"tag": "q", "numerator": "3", "denominator": "1"},
        }
        with self.assertRaisesRegex(ProofObjectError, "does not match"):
            loads_proof(canonical_document(body))

    def test_rejects_false_proof_even_with_valid_digest(self):
        body = self._body()
        body["proof"] = {
            "tag": "normalize",
            "left": {"tag": "q-const", "value": {"tag": "q", "numerator": "2", "denominator": "1"}},
            "right": {"tag": "q-const", "value": {"tag": "q", "numerator": "9", "denominator": "1"}},
            "normal_form": {"tag": "q", "numerator": "2", "denominator": "1"},
        }
        with self.assertRaisesRegex(ProofObjectError, "kernel rejected"):
            loads_proof(canonical_document(body))

    def test_rejects_wrong_kernel_and_unknown_version(self):
        body = self._body()
        body["kernel"] = "arithion-q-equality/9.9"
        with self.assertRaisesRegex(ProofObjectError, "kernel identifier"):
            loads_proof(canonical_document(body))
        body = self._body()
        body["version"] = 2
        with self.assertRaisesRegex(ProofObjectError, "version"):
            loads_proof(canonical_document(body))

    def test_rejects_unknown_tags_and_fields(self):
        body = self._body()
        body["proof"] = {"tag": "execute-python", "code": "pass"}
        with self.assertRaisesRegex(ProofObjectError, "unknown proof rule"):
            loads_proof(canonical_document(body))
        body = self._body()
        body["unexpected"] = True
        with self.assertRaisesRegex(ProofObjectError, "fields mismatch"):
            loads_proof(canonical_document(body))

    def test_rejects_duplicate_keys_float_whitespace_and_wrong_format(self):
        valid = dumps_proof(Normalize(q(2), QAdd(q(1), q(1)), Rational(2)))
        duplicate = valid.replace(
            b'"format":', b'"format":"arithion-proof-object","format":', 1
        )
        whitespace = b" " + valid
        floating = valid.replace(b'"version":1', b'"version":1.0')
        wrong = valid.replace(
            b'"format":"arithion-proof-object"', b'"format":"arithion-core"'
        )
        for data in (duplicate, whitespace, floating, wrong):
            with self.subTest(data=data), self.assertRaises(ProofObjectError):
                loads_proof(data)

    def test_rejects_noncanonical_integer_strings(self):
        body = self._body()
        body["proof"]["left"]["value"]["numerator"] = "02"
        with self.assertRaisesRegex(ProofObjectError, "canonical decimal"):
            loads_proof(canonical_document(body))

    def test_rejects_negative_zero_and_oversized_integer_components(self):
        for value in ("-0", "00", "1" * 4097):
            body = self._body()
            body["proof"]["left"]["value"]["numerator"] = value
            with self.subTest(value=value[:12]), self.assertRaises(ProofObjectError):
                loads_proof(canonical_document(body))

    def test_rejects_escaped_lone_surrogate_as_invalid_utf8_text(self):
        # JSON permits the escape syntactically, but it cannot be represented
        # in the format's canonical UTF-8 encoding.
        with self.assertRaisesRegex(ProofObjectError, "canonically encoded"):
            loads_proof(b'{"format":"\\ud800"}')

    def test_rejects_extreme_json_integer_without_leaking_runtime_error(self):
        payload = b'{"version":' + b"9" * 5000 + b"}"
        with self.assertRaises(ProofObjectError):
            loads_proof(payload)

    def test_rejects_unsupported_input_type_with_format_error(self):
        with self.assertRaisesRegex(ProofObjectError, "must be bytes or str"):
            loads_proof(123)

    def test_rejects_too_large_documents(self):
        with self.assertRaisesRegex(ProofObjectError, "exceeds"):
            loads_proof(b" " * (MAX_PROOF_BYTES + 1))


if __name__ == "__main__":
    unittest.main()
