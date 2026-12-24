"""Local finite operators on graph-indexed degrees of freedom."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable

from arithion.domains.gaussian import GaussianRational
from arithion.domains.matrix import Matrix
from arithion.geometry.graphs import FiniteGraph, is_local_matrix
from arithion.operators.schur import BoundaryResponse, schur_complement


@dataclass(frozen=True)
class LocalOperator:
    graph: FiniteGraph
    matrix: Matrix
    radius: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.graph, FiniteGraph) or not isinstance(self.matrix, Matrix):
            raise TypeError("LocalOperator requires a FiniteGraph and Matrix")
        scalar_type = type(self.matrix.data[0][0])
        if scalar_type not in (Fraction, GaussianRational):
            raise TypeError("local exact operators require Q or Q(i) coefficients")
        if any(type(value) is not scalar_type
               for row in self.matrix.data for value in row):
            raise TypeError("local operator entries must use one exact scalar field")
        if not is_local_matrix(self.matrix, self.graph, self.radius):
            raise ValueError("operator has a nonzero coupling outside the declared graph radius")

    def boundary_response(self, interior: Iterable[str]) -> BoundaryResponse:
        chosen = tuple(interior)
        if len(set(chosen)) != len(chosen):
            raise ValueError("interior vertices must be unique")
        if any(vertex not in self.graph.vertices for vertex in chosen):
            raise KeyError("every interior vertex must belong to the operator graph")
        interior_set = set(chosen)
        boundary = tuple(v for v in self.graph.vertices if v not in interior_set)
        if not boundary:
            raise ValueError("boundary response requires at least one retained vertex")
        eliminated = tuple(
            index for index, vertex in enumerate(self.graph.vertices)
            if vertex in interior_set
        )
        result = schur_complement(self.matrix, eliminated)
        return BoundaryResponse(
            tuple(self.graph.vertices[i] for i in result.retained_indices),
            tuple(self.graph.vertices[i] for i in result.eliminated_indices),
            result.matrix,
        )
