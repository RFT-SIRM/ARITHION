"""Recursive additive gluing of finite operator patches."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from arithion.domains.gaussian import GaussianRational
from arithion.domains.matrix import Matrix
from arithion.operators.schur import BoundaryResponse, schur_complement


@dataclass(frozen=True)
class OperatorPatch:
    """A finite operator contribution with an ordered set of external ports."""

    vertices: tuple[str, ...]
    boundary: tuple[str, ...]
    matrix: Matrix

    def __post_init__(self) -> None:
        if not isinstance(self.vertices, (tuple, list)):
            raise TypeError("patch vertices must be a tuple or list")
        if not isinstance(self.boundary, (tuple, list)):
            raise TypeError("patch boundary must be a tuple or list")
        vertices = tuple(self.vertices)
        boundary = tuple(self.boundary)
        if any(not isinstance(v, str) or not v for v in vertices):
            raise TypeError("patch vertex labels must be non-empty strings")
        if not vertices or len(set(vertices)) != len(vertices):
            raise ValueError("patch vertices must be a non-empty unique sequence")
        if any(not isinstance(v, str) or not v for v in boundary):
            raise TypeError("patch boundary labels must be non-empty strings")
        if not boundary or len(set(boundary)) != len(boundary):
            raise ValueError("patch boundary must be a non-empty unique sequence")
        if not set(boundary).issubset(vertices):
            raise ValueError("patch boundary vertices must belong to the patch")
        if not isinstance(self.matrix, Matrix) or self.matrix.shape != (
            len(vertices), len(vertices)
        ):
            raise ValueError("patch operator must be square in the declared vertex order")
        scalar_type = type(self.matrix.data[0][0])
        if scalar_type not in (Fraction, GaussianRational):
            raise TypeError("operator patches require exact Q or Q(i) coefficients")
        if any(type(value) is not scalar_type
               for row in self.matrix.data for value in row):
            raise TypeError("all patch coefficients must use one exact scalar field")
        object.__setattr__(self, "vertices", vertices)
        object.__setattr__(self, "boundary", boundary)

    @property
    def interior(self) -> tuple[str, ...]:
        boundary = set(self.boundary)
        return tuple(v for v in self.vertices if v not in boundary)


def glue_patches(
    left: OperatorPatch,
    right: OperatorPatch,
    shared_vertices: tuple[str, ...] | list[str],
) -> OperatorPatch:
    """Add two operator contributions after identifying their shared boundary.

    Shared interface degrees of freedom are internalized. Matrix entries from
    each patch are additive contributions to the assembled operator.
    """
    if not isinstance(left, OperatorPatch) or not isinstance(right, OperatorPatch):
        raise TypeError("gluing requires two OperatorPatch values")
    shared = tuple(shared_vertices)
    if not shared or len(set(shared)) != len(shared):
        raise ValueError("gluing requires a non-empty unique interface")
    overlap = set(left.vertices) & set(right.vertices)
    if overlap != set(shared):
        raise ValueError("shared_vertices must equal the complete vertex overlap")
    if not overlap.issubset(left.boundary) or not overlap.issubset(right.boundary):
        raise ValueError("every identified interface vertex must be boundary in both patches")
    if type(left.matrix.data[0][0]) is not type(right.matrix.data[0][0]):
        raise TypeError("glued patches must use the same exact scalar field")

    vertices = left.vertices + tuple(v for v in right.vertices if v not in overlap)
    rank = {vertex: index for index, vertex in enumerate(vertices)}
    zero = left.matrix.data[0][0] * 0
    values = [[zero for _ in vertices] for _ in vertices]
    for patch in (left, right):
        for i, row_vertex in enumerate(patch.vertices):
            for j, column_vertex in enumerate(patch.vertices):
                values[rank[row_vertex]][rank[column_vertex]] += patch.matrix.data[i][j]

    boundary = (
        tuple(v for v in left.boundary if v not in overlap)
        + tuple(v for v in right.boundary if v not in overlap)
    )
    if not boundary:
        raise ValueError("gluing must leave at least one external boundary vertex")
    return OperatorPatch(vertices, boundary, Matrix(values))


@dataclass(frozen=True)
class GluingTree:
    left: OperatorPatch | GluingTree
    right: OperatorPatch | GluingTree
    shared_vertices: tuple[str, ...]

    def __post_init__(self) -> None:
        valid_child = (OperatorPatch, GluingTree)
        if not isinstance(self.left, valid_child) or not isinstance(self.right, valid_child):
            raise TypeError("gluing tree children must be operator patches or gluing trees")
        if not isinstance(self.shared_vertices, (tuple, list)):
            raise TypeError("shared vertices must be a tuple or list")
        shared = tuple(self.shared_vertices)
        if any(not isinstance(vertex, str) or not vertex for vertex in shared):
            raise TypeError("shared vertex labels must be non-empty strings")
        if not shared or len(set(shared)) != len(shared):
            raise ValueError("shared vertices must be a non-empty unique sequence")
        object.__setattr__(self, "shared_vertices", shared)

    def assemble(self) -> OperatorPatch:
        left_patch = self.left.assemble() if isinstance(self.left, GluingTree) else self.left
        right_patch = self.right.assemble() if isinstance(self.right, GluingTree) else self.right
        return glue_patches(left_patch, right_patch, self.shared_vertices)


def recursive_boundary_response(tree: GluingTree) -> BoundaryResponse:
    if not isinstance(tree, GluingTree):
        raise TypeError("recursive boundary response requires a GluingTree")
    patch = tree.assemble()
    boundary_set = set(patch.boundary)
    eliminated = tuple(
        index for index, vertex in enumerate(patch.vertices)
        if vertex not in boundary_set
    )
    result = schur_complement(patch.matrix, eliminated)
    return BoundaryResponse(
        tuple(patch.vertices[i] for i in result.retained_indices),
        tuple(patch.vertices[i] for i in result.eliminated_indices),
        result.matrix,
    )
