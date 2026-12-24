"""Exact tensor products and Kronecker maps over Q."""

from fractions import Fraction as Q

from arithion.core import (
    ApplyTensorMap,
    TensorProductMaps,
    TensorProductVectors,
    evaluate,
    infer,
    linear_map,
    vector,
)
from arithion.core.types import LinearMapType, RAT, TensorLinearMapType, TensorVectorType, VectorType
from arithion.domains import LinearMap, Matrix, TensorLinearMap, TensorVector, Vector


# A : Q^2 -> Q^2 and B : Q -> Q^2.
a = LinearMap(Matrix((
    (Q(1), Q(2)),
    (Q(0), Q(1)),
)))
b = LinearMap(Matrix((
    (Q(3),),
    (Q(4),),
)))

v = Vector((Q(2), Q(5)))
w = Vector((Q(7),))

# Left-major basis: (i,j) -> i * dim(W) + j.
v_tensor_w = TensorVector.from_factors(v, w)
assert v_tensor_w.entries == (Q(14), Q(35))
assert v_tensor_w.coordinate(1, 0) == Q(35)

a_tensor_b = TensorLinearMap(a, b)
assert a_tensor_b.matrix == Matrix((
    (Q(3), Q(6)),
    (Q(4), Q(8)),
    (Q(0), Q(3)),
    (Q(0), Q(4)),
))

lhs = a_tensor_b.apply(v_tensor_w)
rhs = TensorVector.from_factors(a.apply(v), b.apply(w))
assert lhs == rhs
assert lhs.entries == (Q(252), Q(336), Q(105), Q(140))

# The expression core retains both tensor factors during type checking.
a_term = linear_map(a, RAT)
b_term = linear_map(b, RAT)
v_term = vector(v, RAT)
w_term = vector(w, RAT)

tensor_map_term = TensorProductMaps(a_term, b_term)
tensor_vector_term = TensorProductVectors(v_term, w_term)
application_term = ApplyTensorMap(tensor_map_term, tensor_vector_term)

assert infer(tensor_map_term) == TensorLinearMapType(
    LinearMapType(VectorType(2, RAT), VectorType(2, RAT)),
    LinearMapType(VectorType(1, RAT), VectorType(2, RAT)),
)
assert infer(tensor_vector_term) == TensorVectorType(
    VectorType(2, RAT),
    VectorType(1, RAT),
)
assert evaluate(application_term) == lhs

print(f"v tensor w = {v_tensor_w.entries}")
print(f"A tensor B matrix = {a_tensor_b.matrix.data}")
print(f"(A tensor B)(v tensor w) = {lhs.entries}")
print("typed tensor-factor identity: PASS")
