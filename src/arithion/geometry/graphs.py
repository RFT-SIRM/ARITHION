"""Finite simple graphs with deterministic vertex and edge order."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable

from arithion.domains.matrix import Matrix


@dataclass(frozen=True)
class FiniteGraph:
    vertices: tuple[str, ...]
    edges: tuple[tuple[str, str], ...]

    def __init__(self, vertices: Iterable[str], edges: Iterable[tuple[str, str]]) -> None:
        ordered_vertices = tuple(vertices)
        if not ordered_vertices:
            raise ValueError("a finite graph must contain at least one vertex")
        if any(not isinstance(v, str) or not v for v in ordered_vertices):
            raise TypeError("graph vertices must be non-empty strings")
        if len(set(ordered_vertices)) != len(ordered_vertices):
            raise ValueError("graph vertices must be unique")
        rank = {vertex: index for index, vertex in enumerate(ordered_vertices)}
        canonical_edges: set[tuple[str, str]] = set()
        for edge in edges:
            if not isinstance(edge, tuple) or len(edge) != 2:
                raise TypeError("each graph edge must be a pair of vertices")
            left, right = edge
            if left not in rank or right not in rank:
                raise ValueError("every edge endpoint must belong to the graph")
            if left == right:
                raise ValueError("self-loops are not part of a simple graph")
            canonical = (left, right) if rank[left] < rank[right] else (right, left)
            if canonical in canonical_edges:
                raise ValueError(f"duplicate undirected edge: {canonical!r}")
            canonical_edges.add(canonical)
        ordered_edges = tuple(sorted(
            canonical_edges, key=lambda e: (rank[e[0]], rank[e[1]])
        ))
        object.__setattr__(self, "vertices", ordered_vertices)
        object.__setattr__(self, "edges", ordered_edges)

    def _vertex(self, vertex: str) -> None:
        if vertex not in self.vertices:
            raise KeyError(f"unknown graph vertex: {vertex!r}")

    def neighbors(self, vertex: str) -> tuple[str, ...]:
        self._vertex(vertex)
        adjacent = {
            right if left == vertex else left
            for left, right in self.edges
            if left == vertex or right == vertex
        }
        return tuple(v for v in self.vertices if v in adjacent)

    def degree(self, vertex: str) -> int:
        return len(self.neighbors(vertex))

    def connected_components(self) -> tuple[tuple[str, ...], ...]:
        unseen = set(self.vertices)
        components: list[tuple[str, ...]] = []
        for start in self.vertices:
            if start not in unseen:
                continue
            unseen.remove(start)
            queue = deque([start])
            component: list[str] = []
            while queue:
                current = queue.popleft()
                component.append(current)
                for neighbor in self.neighbors(current):
                    if neighbor in unseen:
                        unseen.remove(neighbor)
                        queue.append(neighbor)
            components.append(tuple(component))
        return tuple(components)

    def shortest_path(self, start: str, finish: str) -> tuple[str, ...] | None:
        self._vertex(start)
        self._vertex(finish)
        if start == finish:
            return (start,)
        parent: dict[str, str | None] = {start: None}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbor in self.neighbors(current):
                if neighbor in parent:
                    continue
                parent[neighbor] = current
                if neighbor == finish:
                    path = [finish]
                    cursor = finish
                    while parent[cursor] is not None:
                        previous = parent[cursor]
                        assert previous is not None
                        cursor = previous
                        path.append(cursor)
                    return tuple(reversed(path))
                queue.append(neighbor)
        return None

    def distance(self, left: str, right: str) -> int | None:
        path = self.shortest_path(left, right)
        return None if path is None else len(path) - 1

    def induced_subgraph(self, vertices: Iterable[str]) -> FiniteGraph:
        selected = tuple(vertices)
        if not selected:
            raise ValueError("an induced subgraph must contain at least one vertex")
        if len(set(selected)) != len(selected):
            raise ValueError("induced-subgraph vertices must be unique")
        for vertex in selected:
            self._vertex(vertex)
        chosen = set(selected)
        ordered = tuple(v for v in self.vertices if v in chosen)
        edges = tuple(e for e in self.edges if e[0] in chosen and e[1] in chosen)
        return FiniteGraph(ordered, edges)

    def vertex_boundary(self, region: Iterable[str]) -> tuple[str, ...]:
        """Vertices in region adjacent to at least one vertex outside it."""
        selected = set(region)
        for vertex in selected:
            self._vertex(vertex)
        return tuple(
            vertex for vertex in self.vertices
            if vertex in selected and any(n not in selected for n in self.neighbors(vertex))
        )

    def exterior_boundary(self, region: Iterable[str]) -> tuple[str, ...]:
        """Vertices outside region that are adjacent to the region."""
        selected = set(region)
        for vertex in selected:
            self._vertex(vertex)
        outside = {
            neighbor for vertex in selected for neighbor in self.neighbors(vertex)
            if neighbor not in selected
        }
        return tuple(v for v in self.vertices if v in outside)

    def laplacian(self) -> Matrix[int]:
        """Return the exact integer graph Laplacian D - A."""
        rank = {vertex: index for index, vertex in enumerate(self.vertices)}
        size = len(self.vertices)
        values = [[0 for _ in range(size)] for _ in range(size)]
        for vertex in self.vertices:
            values[rank[vertex]][rank[vertex]] = self.degree(vertex)
        for left, right in self.edges:
            i, j = rank[left], rank[right]
            values[i][j] = -1
            values[j][i] = -1
        return Matrix(values)


def is_local_matrix(matrix: Matrix, graph: FiniteGraph, radius: int = 1) -> bool:
    """Check that nonzero off-diagonal entries are within graph distance radius."""
    if not isinstance(matrix, Matrix) or not isinstance(graph, FiniteGraph):
        raise TypeError("locality requires a Matrix and FiniteGraph")
    if isinstance(radius, bool) or not isinstance(radius, int) or radius < 0:
        raise ValueError("locality radius must be a non-negative integer")
    size = len(graph.vertices)
    if matrix.shape != (size, size):
        raise ValueError("operator shape must match the graph's vertex order")
    for i in range(size):
        for j in range(size):
            if i == j or matrix.data[i][j] == matrix.data[i][j] * 0:
                continue
            distance = graph.distance(graph.vertices[i], graph.vertices[j])
            if distance is None or distance > radius:
                return False
    return True
