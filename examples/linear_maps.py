"""Exact finite indices, vectors, and linear maps over Q."""

from fractions import Fraction as Q

from arithion.core import (
    ApplyLinearMap,
    ComposeLinearMaps,
    ScaleVector,
    evaluate,
    infer,
    linear_map,
    rational,
    vector,
)
from arithion.core.types import LinearMapType, RAT, VectorType
from arithion.domains import FiniteIndex, LinearMap, Matrix, Vector


# A : Q^3 -> Q^2. Matrix rows are codomain coordinates.
a = LinearMap(Matrix((
    (Q(1), Q(2), Q(0)),
    (Q(0), Q(1), Q(1)),
)))
x = Vector((Q(2), Q(1), Q(3)))
y = a.apply(x)
assert y == Vector((Q(4), Q(4)))

# Finite indices are zero-based and carry their cardinality.
second_coordinate = y[FiniteIndex(1, 2)]
assert second_coordinate == Q(4)

# The public typed core checks dimensions before evaluation.
a_term = linear_map(a, RAT)
x_term = vector(x, RAT)
application = ApplyLinearMap(a_term, x_term)
assert infer(application) == VectorType(2, RAT)
assert evaluate(application) == y

# Scalar multiplication and map composition are explicit IR nodes.
scaled = ScaleVector(x_term, rational(Q(3, 2)))
assert evaluate(scaled) == Vector((Q(3), Q(3, 2), Q(9, 2)))

b = LinearMap(Matrix((
    (Q(1), Q(0)),
    (Q(0), Q(1)),
    (Q(1), Q(1)),
)))  # B : Q^2 -> Q^3
composed = ComposeLinearMaps(a_term, linear_map(b, RAT))
assert infer(composed) == LinearMapType(VectorType(2, RAT), VectorType(2, RAT))
assert evaluate(composed) == a.compose(b)

print(f"A(x) = {y.entries}")
print(f"second coordinate = {second_coordinate}")
print(f"A(3/2 x) = {evaluate(ApplyLinearMap(a_term, scaled)).entries}")
print("typed composition A o B: PASS")
