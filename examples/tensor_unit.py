"""The distinguished tensor unit, left/right unitors, and triangle identity."""

from fractions import Fraction as Q

from arithion.core import (
    ApplyTensorSpaceMap,
    GAUSSIAN_RAT,
    RAT,
    TensorUnitType,
    VectorType,
    evaluate,
    tensor_associator,
    tensor_left_unitor,
    tensor_right_unitor,
    tensor_unit,
    tensor_vector,
    vector,
)
from arithion.domains.gaussian import GaussianRational
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import (
    TensorSpaceMap,
    TensorUnitValue,
    TensorVector,
)
from arithion.domains.vector import Vector


# I is a distinguished object, not an arbitrary one-dimensional vector space.
unit_term = tensor_unit(RAT)
unit = evaluate(unit_term)
assert isinstance(unit, TensorUnitValue)
assert unit_term.type == TensorUnitType(RAT)
ordinary_line = vector(Vector((Q(1),)), RAT)
assert ordinary_line.type == VectorType(1, RAT)
assert unit_term.type != ordinary_line.type

v = Vector((Q(2), Q(3), Q(5)))
left_source = TensorVector.from_factors(unit, v)
right_source = TensorVector.from_factors(v, unit)

left_term = ApplyTensorSpaceMap(
    tensor_left_unitor(VectorType(3, RAT)),
    tensor_vector(left_source, TensorUnitType(RAT), VectorType(3, RAT)),
)
right_term = ApplyTensorSpaceMap(
    tensor_right_unitor(VectorType(3, RAT)),
    tensor_vector(right_source, VectorType(3, RAT), TensorUnitType(RAT)),
)
assert evaluate(left_term) == v
assert evaluate(right_term) == v

left_runtime = evaluate(tensor_left_unitor(VectorType(3, RAT)))
right_runtime = evaluate(tensor_right_unitor(VectorType(3, RAT)))
assert left_runtime.inverse().apply(v) == left_source
assert right_runtime.inverse().apply(v) == right_source
assert left_runtime.inverse().compose(left_runtime) == TensorSpaceMap.identity(
    left_runtime.domain_shape
)
assert right_runtime.inverse().compose(right_runtime) == TensorSpaceMap.identity(
    right_runtime.domain_shape
)

# Naturality: lambda_W o (id_I tensor f) = f o lambda_V.
f = LinearMap(Matrix((
    (Q(1), Q(2)),
    (Q(0), Q(1)),
    (Q(3), Q(4)),
)))
identity_unit = Matrix.identity(1, Q(1))
lambda_v = TensorSpaceMap.left_unitor(2).matrix(Q(1))
lambda_w = TensorSpaceMap.left_unitor(3).matrix(Q(1))
assert lambda_w @ identity_unit.kronecker(f.matrix) == f.matrix @ lambda_v

# Naturality: rho_W o (f tensor id_I) = f o rho_V.
rho_v = TensorSpaceMap.right_unitor(2).matrix(Q(1))
rho_w = TensorSpaceMap.right_unitor(3).matrix(Q(1))
assert rho_w @ f.matrix.kronecker(identity_unit) == f.matrix @ rho_v

# Triangle identity:
# (rho_A tensor id_B) = (id_A tensor lambda_B) o alpha_(A,I,B).
a, b = 2, 3
unit_shape = unit.shape
alpha = TensorSpaceMap.associator(a, unit_shape, b)
left_path = TensorSpaceMap.right_unitor(a).tensor(TensorSpaceMap.identity(b))
right_path = TensorSpaceMap.identity(a).tensor(TensorSpaceMap.left_unitor(b))
right_path = right_path.compose(alpha)
assert left_path.domain_shape == right_path.domain_shape
assert left_path.codomain_shape == right_path.codomain_shape
assert left_path.index_map == right_path.index_map

# The typed associator accepts the distinguished unit as its middle factor.
typed_alpha = tensor_associator(
    VectorType(a, RAT),
    TensorUnitType(RAT),
    VectorType(b, RAT),
)
assert typed_alpha.type.domain.size == typed_alpha.type.codomain.size
assert evaluate(typed_alpha).dimension == a * b

# The canonical unit basis is also available over Q(i).
gaussian_unit = evaluate(tensor_unit(GAUSSIAN_RAT))
assert gaussian_unit == TensorUnitValue(GaussianRational(1))

print("distinguished tensor unit vs Vector(1): PASS")
print("left unitor and inverse: PASS")
print("right unitor and inverse: PASS")
print("left unitor naturality: FINITE CHECK PASS")
print("right unitor naturality: FINITE CHECK PASS")
print("triangle identity: FINITE CHECK PASS")
