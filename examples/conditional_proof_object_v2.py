"""End-to-end conditional Q-equality v0.2 proof-object example."""

from arithion.core.proof_kernel_v2 import (
    Assume, Equality, ProofContext, QConst, QVar, Rational, Trans,
)
from arithion.core.proof_object_v2 import dumps_proof, loads_proof
from arithion.core.independent_proof_verifier_v2 import verify_proof_bytes


context = ProofContext(
    variables=("x", "y"),
    assumptions=(
        Equality(QVar(0), QVar(1)),
        Equality(QVar(1), QConst(Rational(3))),
    ),
)
proof = Trans(Assume(0), Assume(1))

encoded = dumps_proof(context, proof)
primary = loads_proof(encoded)
independent = verify_proof_bytes(encoded)

expected_assumptions = (
    (("var", 0), ("var", 1)),
    (("var", 1), ("q", 3, 1)),
)
assert primary.context == context
assert primary.is_conditional
assert primary.statement == Equality(QVar(0), QConst(Rational(3)))
assert independent.variables == ("x", "y")
assert independent.assumptions == expected_assumptions
assert independent.left == ("var", 0)
assert independent.right == ("q", 3, 1)
assert independent.is_conditional
assert primary.digest_sha256 == independent.digest_sha256

print("conditional_proof_object_v2_round_trip: PASS")
