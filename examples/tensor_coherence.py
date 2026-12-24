"""Recursive tensor factors, structural maps, and finite coherence checks."""

from fractions import Fraction as Q

from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import TensorLinearMap, TensorShape, TensorSpaceMap, TensorVector
from arithion.domains.vector import Vector


def require_same_map(left: TensorSpaceMap, right: TensorSpaceMap, label: str) -> None:
    assert left.domain_shape == right.domain_shape, label + ": domain mismatch"
    assert left.codomain_shape == right.codomain_shape, label + ": codomain mismatch"
    assert left.index_map == right.index_map, label + ": coordinate permutation mismatch"


# Recursive parenthesization is retained, while leaf coordinates are lexicographic.
v = Vector((Q(1), Q(2)))
w = Vector((Q(3), Q(4), Q(5)))
x = Vector((Q(6), Q(7)))
left_tree = TensorVector.from_factors(TensorVector.from_factors(v, w), x)
right_tree = TensorVector.from_factors(v, TensorVector.from_factors(w, x))
assert left_tree.entries == right_tree.entries
assert left_tree.shape == TensorShape(TensorShape(2, 3), 2)
assert right_tree.shape == TensorShape(2, TensorShape(3, 2))

associator = TensorSpaceMap.associator(2, 3, 2)
reassociated = associator.apply(left_tree)
assert reassociated.shape == right_tree.shape
assert reassociated == right_tree
assert associator.inverse().apply(reassociated) == left_tree

# The swap is a genuine permutation: (i,j) -> (j,i).
source = TensorVector(2, 3, tuple(Q(i) for i in range(6)))
swapped = TensorSpaceMap.swap(2, 3).apply(source)
assert swapped.entries == (Q(0), Q(3), Q(1), Q(4), Q(2), Q(5))
assert TensorSpaceMap.swap(2, 3).inverse().apply(swapped) == source

# Pentagon: ((A B) C) D -> A (B (C D)).
a, b, c, d = 2, 3, 2, 2
alpha_abc = TensorSpaceMap.associator(a, b, c)
alpha_a_bc_d = TensorSpaceMap.associator(a, TensorShape(b, c), d)
alpha_bcd = TensorSpaceMap.associator(b, c, d)
alpha_ab_cd = TensorSpaceMap.associator(TensorShape(a, b), c, d)
alpha_a_b_cd = TensorSpaceMap.associator(a, b, TensorShape(c, d))

pentagon_left = alpha_abc.tensor(TensorSpaceMap.identity(d))
pentagon_left = alpha_a_bc_d.compose(pentagon_left)
pentagon_left = TensorSpaceMap.identity(a).tensor(alpha_bcd).compose(pentagon_left)
pentagon_right = alpha_a_b_cd.compose(alpha_ab_cd)
require_same_map(pentagon_left, pentagon_right, "pentagon")

# First hexagon: A (B C) -> (B C) A.
a, b, c = 2, 3, 2
alpha_abc = TensorSpaceMap.associator(a, b, c)
alpha_bac = TensorSpaceMap.associator(b, a, c)
alpha_bca = TensorSpaceMap.associator(b, c, a)
swap_ab = TensorSpaceMap.swap(a, b)
swap_ac = TensorSpaceMap.swap(a, c)

hexagon_one = alpha_abc.inverse()
hexagon_one = swap_ab.tensor(TensorSpaceMap.identity(c)).compose(hexagon_one)
hexagon_one = alpha_bac.compose(hexagon_one)
hexagon_one = TensorSpaceMap.identity(b).tensor(swap_ac).compose(hexagon_one)
hexagon_one = alpha_bca.inverse().compose(hexagon_one)
direct_one = TensorSpaceMap.swap(a, TensorShape(b, c))
require_same_map(hexagon_one, direct_one, "first hexagon")

# Second hexagon: (A B) C -> C (A B).
alpha_acb = TensorSpaceMap.associator(a, c, b)
alpha_cab = TensorSpaceMap.associator(c, a, b)
swap_bc = TensorSpaceMap.swap(b, c)

hexagon_two = alpha_abc
hexagon_two = TensorSpaceMap.identity(a).tensor(swap_bc).compose(hexagon_two)
hexagon_two = alpha_acb.inverse().compose(hexagon_two)
hexagon_two = swap_ac.tensor(TensorSpaceMap.identity(b)).compose(hexagon_two)
hexagon_two = alpha_cab.compose(hexagon_two)
direct_two = TensorSpaceMap.swap(TensorShape(a, b), c)
require_same_map(hexagon_two, direct_two, "second hexagon")

# Naturality of the swap for finite linear maps:
# c_(V',W') o (A tensor B) = (B tensor A) o c_(V,W).
map_a = LinearMap(Matrix((
    (Q(1), Q(2)),
    (Q(0), Q(1)),
    (Q(1), Q(0)),
)))
map_b = LinearMap(Matrix((
    (Q(2), Q(1), Q(0)),
    (Q(0), Q(1), Q(3)),
)))
lhs = TensorSpaceMap.swap(3, 2).matrix(Q(1)) @ TensorLinearMap(map_a, map_b).matrix
rhs = TensorLinearMap(map_b, map_a).matrix @ TensorSpaceMap.swap(2, 3).matrix(Q(1))
assert lhs.shape == rhs.shape == (6, 6)
assert lhs == rhs

print(f"recursive tensor dimension = {left_tree.dimension}")
print("associator and inverse: PASS")
print("swap and inverse: PASS")
print("pentagon: FINITE CHECK PASS")
print("first hexagon: FINITE CHECK PASS")
print("second hexagon: FINITE CHECK PASS")
print("swap naturality: FINITE CHECK PASS")
