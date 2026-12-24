"""Create and independently verify a portable rational-equality proof object."""

from arithion.core.proof_kernel import Normalize, QAdd, QConst, QMul, Rational
from arithion.core.proof_object import dumps_proof, loads_proof


def q(n, d=1):
    return QConst(Rational(n, d))


left = QAdd(q(1, 6), QMul(q(2, 3), q(3, 4)))
right = q(2, 3)
proof = Normalize(left, right, Rational(2, 3))

document = dumps_proof(proof)
verified = loads_proof(document)

assert verified.statement.left == left
assert verified.statement.right == right
assert verified.kernel_id == "arithion-q-equality/0.1"

print("proof_object_round_trip: PASS")
print(f"kernel: {verified.kernel_id}")
print(f"sha256: {verified.digest_sha256}")
