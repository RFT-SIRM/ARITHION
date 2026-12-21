import hashlib
import json
import random
import unittest
from fractions import Fraction

from arithion.core.proof_kernel import (
    CongrAdd, CongrMul, CongrNeg, Normalize, QAdd, QConst, QMul, QNeg,
    Rational, Refl, Symm, Trans,
)
from arithion.core.proof_object import dumps_proof, loads_proof, ProofObjectError
from arithion.core.independent_proof_verifier import (
    IndependentVerificationError, verify_proof_bytes,
)


def q(n, d=1):
    return QConst(Rational(n, d))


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


class IndependentVerifierTests(unittest.TestCase):
    def test_all_primitive_rules_agree_with_primary_verifier(self):
        p = Normalize(q(1), QAdd(q(0), q(1)), Rational(1))
        p2 = Normalize(QAdd(q(0), q(1)), QMul(q(1), q(1)), Rational(1))
        proofs = (
            Refl(q(7)), p, Symm(p), Trans(p, p2),
            CongrAdd(p, Refl(q(3))),
            CongrMul(p, Refl(q(5))),
            CongrNeg(p),
        )
        for proof in proofs:
            with self.subTest(rule=type(proof).__name__):
                raw = dumps_proof(proof)
                independent = verify_proof_bytes(raw)
                primary = loads_proof(raw)
                self.assertEqual(independent.kernel, primary.kernel_id)
                self.assertEqual(independent.digest_sha256, primary.digest_sha256)

    def test_deterministic_fraction_differential_corpus(self):
        rng = random.Random(20261222)

        def build(depth):
            if depth == 0 or rng.random() < 0.3:
                f = Fraction(rng.randint(-50, 50), rng.randint(1, 23))
                return q(f.numerator, f.denominator), f
            op = rng.choice(("add", "mul", "neg"))
            if op == "neg":
                expr, value = build(depth - 1)
                return QNeg(expr), -value
            left, lv = build(depth - 1)
            right, rv = build(depth - 1)
            if op == "add":
                return QAdd(left, right), lv + rv
            return QMul(left, right), lv * rv

        for _ in range(160):
            left, value = build(4)
            right = q(value.numerator, value.denominator)
            raw = dumps_proof(Normalize(left, right, Rational(value.numerator, value.denominator)))
            self.assertEqual(
                verify_proof_bytes(raw).digest_sha256,
                loads_proof(raw).digest_sha256,
            )

    def test_rejects_false_certificate_after_digest_is_recomputed(self):
        raw = dumps_proof(Normalize(q(2), QAdd(q(1), q(1)), Rational(2)))
        body = json.loads(raw)
        body["proof"] = {
            "tag": "normalize",
            "left": {"tag": "q-const", "value": {"tag": "q", "numerator": "2", "denominator": "1"}},
            "right": {"tag": "q-const", "value": {"tag": "q", "numerator": "9", "denominator": "1"}},
            "normal_form": {"tag": "q", "numerator": "2", "denominator": "1"},
        }
        body.pop("sha256")
        forged = canonical(body)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(forged)
        with self.assertRaises(ProofObjectError):
            loads_proof(forged)

    def test_rejects_declared_statement_mismatch(self):
        raw = dumps_proof(Normalize(q(2), QAdd(q(1), q(1)), Rational(2)))
        body = json.loads(raw)
        body["statement"]["left"]["value"]["numerator"] = "3"
        body.pop("sha256")
        forged = canonical(body)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(forged)

    def test_rejects_unknown_rule_and_wrong_kernel(self):
        raw = dumps_proof(Refl(q(1)))
        body = json.loads(raw)
        body["proof"] = {"tag": "execute", "source": "ignored"}
        body.pop("sha256")
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(canonical(body))
        body = json.loads(raw)
        body["kernel"] = "other-kernel"
        body.pop("sha256")
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(canonical(body))

    def test_rejects_duplicate_keys_floats_and_noncanonical_bytes(self):
        raw = dumps_proof(Refl(q(1)))
        duplicate = raw.replace(
            b'"format":', b'"format":"arithion-proof-object","format":', 1
        )
        for candidate in (duplicate, b" " + raw, raw.replace(b'"version":1', b'"version":1.0')):
            with self.subTest(candidate=candidate[:50]):
                with self.assertRaises(IndependentVerificationError):
                    verify_proof_bytes(candidate)

    def test_rejects_unicode_surrogate_and_oversized_integer_token(self):
        for candidate in (
            b'{"format":"\\ud800"}',
            b'{"version":' + b"9" * 5000 + b"}",
        ):
            with self.subTest(candidate=candidate[:40]):
                with self.assertRaises(IndependentVerificationError):
                    verify_proof_bytes(candidate)

    def test_both_verifiers_reject_intermediate_integer_growth(self):
        # Each encoded operand is exactly at the allowed 4096-digit bound,
        # while their product exceeds it. The proof and statement are
        # otherwise structurally well-formed and carry a recomputed digest.
        large = "1" + "0" * 4095
        atom = {
            "tag": "q-const",
            "value": {"tag": "q", "numerator": large, "denominator": "1"},
        }
        product = {"tag": "q-mul", "left": atom, "right": atom}
        zero = {"tag": "q", "numerator": "0", "denominator": "1"}
        body = {
            "format": "arithion-proof-object",
            "version": 1,
            "kernel": "arithion-q-equality/0.1",
            "statement": {
                "tag": "q-equality", "left": product, "right": product,
            },
            "proof": {
                "tag": "normalize",
                "left": product,
                "right": product,
                "normal_form": zero,
            },
        }
        oversized = canonical(body)
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(oversized)
        with self.assertRaises(ProofObjectError):
            loads_proof(oversized)

    def test_rejects_noncanonical_rational_and_input_type(self):
        raw = dumps_proof(Refl(q(1)))
        body = json.loads(raw)
        body["proof"]["expression"]["value"]["numerator"] = "02"
        body.pop("sha256")
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(canonical(body))
        with self.assertRaises(IndependentVerificationError):
            verify_proof_bytes(123)


if __name__ == "__main__":
    unittest.main()
