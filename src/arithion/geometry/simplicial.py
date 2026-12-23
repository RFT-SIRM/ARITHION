"""Finite abstract simplicial complexes and exact simplicial boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Mapping

from arithion.geometry.graphs import FiniteGraph

Simplex = tuple[str, ...]


@dataclass(frozen=True)
class SimplicialBoundary:
    """Integer matrix for one boundary map, including zero-dimensional shapes."""

    degree: int
    domain_basis: tuple[Simplex, ...]
    codomain_basis: tuple[Simplex, ...]
    entries: tuple[tuple[int, ...], ...]

    def __post_init__(self) -> None:
        if isinstance(self.degree, bool) or not isinstance(self.degree, int) or self.degree < 0:
            raise ValueError("boundary degree must be a non-negative integer")

        def freeze_basis(value, name: str) -> tuple[Simplex, ...]:
            if not isinstance(value, (tuple, list)):
                raise TypeError(f"{name} must be a tuple or list")
            result = []
            for simplex in value:
                if not isinstance(simplex, (tuple, list)):
                    raise TypeError(f"{name} entries must be vertex sequences")
                frozen_simplex = tuple(simplex)
                if any(not isinstance(vertex, str) or not vertex
                       for vertex in frozen_simplex):
                    raise TypeError("simplicial vertices must be non-empty strings")
                if len(set(frozen_simplex)) != len(frozen_simplex):
                    raise ValueError("a simplex cannot repeat a vertex")
                result.append(frozen_simplex)
            return tuple(result)

        domain_basis = freeze_basis(self.domain_basis, "domain_basis")
        codomain_basis = freeze_basis(self.codomain_basis, "codomain_basis")
        if not isinstance(self.entries, (tuple, list)):
            raise TypeError("boundary entries must be a tuple or list of rows")
        rows = []
        for row in self.entries:
            if not isinstance(row, (tuple, list)):
                raise TypeError("boundary matrix rows must be tuples or lists")
            rows.append(tuple(row))
        entries = tuple(rows)
        if len(entries) != len(codomain_basis):
            raise ValueError("boundary matrix has the wrong row count")
        if any(len(row) != len(domain_basis) for row in entries):
            raise ValueError("boundary matrix has the wrong column count")
        if any(isinstance(v, bool) or not isinstance(v, int)
               for row in entries for v in row):
            raise TypeError("simplicial boundary coefficients must be integers")
        object.__setattr__(self, "domain_basis", domain_basis)
        object.__setattr__(self, "codomain_basis", codomain_basis)
        object.__setattr__(self, "entries", entries)

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.codomain_basis), len(self.domain_basis)

    def coefficient(self, face: Simplex, simplex: Simplex) -> int:
        try:
            row = self.codomain_basis.index(face)
            column = self.domain_basis.index(simplex)
        except ValueError as exc:
            raise KeyError("simplex is not in the corresponding boundary basis") from exc
        return self.entries[row][column]

    def apply(self, chain: Mapping[Simplex, int]) -> dict[Simplex, int]:
        if not isinstance(chain, Mapping):
            raise TypeError("a chain must map simplices to integer coefficients")
        columns: dict[int, int] = {}
        for simplex, coefficient in chain.items():
            if simplex not in self.domain_basis:
                raise KeyError(f"simplex is not in C_{self.degree}: {simplex!r}")
            if isinstance(coefficient, bool) or not isinstance(coefficient, int):
                raise TypeError("chain coefficients must be integers")
            columns[self.domain_basis.index(simplex)] = coefficient
        output: dict[Simplex, int] = {}
        for row, face in enumerate(self.codomain_basis):
            value = sum(self.entries[row][column] * coefficient
                        for column, coefficient in columns.items())
            if value:
                output[face] = value
        return output

    def compose(self, inner: SimplicialBoundary) -> SimplicialBoundary:
        """Return self after inner; intermediate oriented bases must match."""
        if not isinstance(inner, SimplicialBoundary):
            raise TypeError("boundary composition requires another SimplicialBoundary")
        if inner.codomain_basis != self.domain_basis:
            raise ValueError("boundary composition basis does not match")
        entries = tuple(
            tuple(
                sum(self.entries[i][k] * inner.entries[k][j]
                    for k in range(len(self.domain_basis)))
                for j in range(len(inner.domain_basis))
            )
            for i in range(len(self.codomain_basis))
        )
        return SimplicialBoundary(
            inner.degree, inner.domain_basis, self.codomain_basis, entries
        )

    @property
    def is_zero(self) -> bool:
        return all(value == 0 for row in self.entries for value in row)


@dataclass(frozen=True)
class FiniteSimplicialComplex:
    """Finite abstract simplicial complex specified by maximal non-empty simplices."""

    vertices: tuple[str, ...]
    maximal_simplices: tuple[Simplex, ...]
    _simplices: tuple[tuple[Simplex, ...], ...]

    def __init__(
        self,
        maximal_simplices: Iterable[Iterable[str]],
        vertex_order: Iterable[str] | None = None,
    ) -> None:
        raw = tuple(tuple(simplex) for simplex in maximal_simplices)
        if not raw:
            raise ValueError("a simplicial complex requires at least one maximal simplex")
        if any(not simplex for simplex in raw):
            raise ValueError("maximal simplices must be non-empty")
        if any(any(not isinstance(v, str) or not v for v in simplex) for simplex in raw):
            raise TypeError("simplicial vertices must be non-empty strings")
        if any(len(set(simplex)) != len(simplex) for simplex in raw):
            raise ValueError("a simplex cannot repeat a vertex")

        union = set(v for simplex in raw for v in simplex)
        if vertex_order is None:
            vertices = tuple(sorted(union))
        else:
            vertices = tuple(vertex_order)
            if len(set(vertices)) != len(vertices) or set(vertices) != union:
                raise ValueError("vertex_order must list every complex vertex exactly once")
        rank = {vertex: index for index, vertex in enumerate(vertices)}
        facets = tuple(sorted(
            (tuple(sorted(simplex, key=rank.__getitem__)) for simplex in raw),
            key=lambda simplex: tuple(rank[v] for v in simplex),
        ))
        if len(set(facets)) != len(facets):
            raise ValueError("maximal simplices must be unique")
        facet_sets = tuple(frozenset(simplex) for simplex in facets)
        for i, left in enumerate(facet_sets):
            if any(left < right for j, right in enumerate(facet_sets) if i != j):
                raise ValueError("each supplied simplex must be maximal; remove contained faces")

        by_dimension: list[set[Simplex]] = [
            set() for _ in range(max(len(simplex) for simplex in facets))
        ]
        for facet in facets:
            for size in range(1, len(facet) + 1):
                for face in combinations(facet, size):
                    by_dimension[size - 1].add(face)
        simplices = tuple(
            tuple(sorted(level, key=lambda s: tuple(rank[v] for v in s)))
            for level in by_dimension
        )
        object.__setattr__(self, "vertices", vertices)
        object.__setattr__(self, "maximal_simplices", facets)
        object.__setattr__(self, "_simplices", simplices)

    @property
    def dimension(self) -> int:
        return len(self._simplices) - 1

    def simplices(self, degree: int) -> tuple[Simplex, ...]:
        if isinstance(degree, bool) or not isinstance(degree, int):
            raise TypeError("simplex degree must be an integer")
        if degree < 0 or degree > self.dimension:
            raise ValueError("simplex degree is outside the complex dimension")
        return self._simplices[degree]

    @property
    def f_vector(self) -> tuple[int, ...]:
        return tuple(len(level) for level in self._simplices)

    @property
    def euler_characteristic(self) -> int:
        return sum((-1) ** degree * count for degree, count in enumerate(self.f_vector))

    def boundary_operator(self, degree: int) -> SimplicialBoundary:
        domain = self.simplices(degree)
        codomain = () if degree == 0 else self.simplices(degree - 1)
        row_index = {simplex: index for index, simplex in enumerate(codomain)}
        values = [[0 for _ in domain] for _ in codomain]
        for column, simplex in enumerate(domain):
            if degree == 0:
                continue
            for omitted in range(len(simplex)):
                face = simplex[:omitted] + simplex[omitted + 1:]
                values[row_index[face]][column] += -1 if omitted % 2 else 1
        return SimplicialBoundary(
            degree, domain, codomain, tuple(tuple(row) for row in values)
        )

    def boundary_squared_is_zero(self) -> bool:
        for degree in range(2, self.dimension + 1):
            if not self.boundary_operator(degree - 1).compose(
                self.boundary_operator(degree)
            ).is_zero:
                return False
        return True

    def one_skeleton(self) -> FiniteGraph:
        edges = {
            pair
            for facet in self.maximal_simplices
            for pair in combinations(facet, 2)
        }
        rank = {vertex: index for index, vertex in enumerate(self.vertices)}
        ordered = sorted(edges, key=lambda edge: (rank[edge[0]], rank[edge[1]]))
        return FiniteGraph(self.vertices, ordered)
