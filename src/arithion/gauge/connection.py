"""Finite SU(2) lattice connections and ordered path holonomy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from arithion.geometry.graphs import FiniteGraph
from arithion.gauge.su2 import SU2Element


@dataclass(frozen=True)
class GaugeConnection:
    """One SU(2) link per canonical edge; reverse transport is its inverse.

    Holonomy multiplies link matrices from left to right in traversal order.
    """

    graph: FiniteGraph
    links: tuple[tuple[tuple[str, str], SU2Element], ...]

    def __init__(self, graph: FiniteGraph, links: Mapping[tuple[str, str], SU2Element]) -> None:
        if not isinstance(graph, FiniteGraph):
            raise TypeError("a gauge connection requires a FiniteGraph")
        if not isinstance(links, Mapping):
            raise TypeError("links must map canonical graph edges to SU(2) elements")
        expected = set(graph.edges)
        supplied = set(links)
        if supplied != expected:
            raise ValueError(
                f"link assignment must cover every canonical edge exactly; "
                f"missing={sorted(expected - supplied)!r}, extra={sorted(supplied - expected)!r}"
            )
        ordered = []
        for edge in graph.edges:
            value = links[edge]
            if not isinstance(value, SU2Element):
                raise TypeError("every link variable must be an SU2Element")
            ordered.append((edge, value))
        object.__setattr__(self, "graph", graph)
        object.__setattr__(self, "links", tuple(ordered))

    def transport(self, start: str, finish: str) -> SU2Element:
        if start not in self.graph.vertices or finish not in self.graph.vertices:
            raise KeyError("transport endpoints must belong to the graph")
        if start == finish:
            return SU2Element.identity()
        rank = {vertex: index for index, vertex in enumerate(self.graph.vertices)}
        reverse = rank[start] > rank[finish]
        canonical = (finish, start) if reverse else (start, finish)
        for edge, value in self.links:
            if edge == canonical:
                return value.inverse() if reverse else value
        raise KeyError(f"no graph edge joins {start!r} and {finish!r}")

    def holonomy(self, path: Iterable[str]) -> SU2Element:
        vertices = tuple(path)
        if not vertices:
            raise ValueError("a holonomy path must contain at least one vertex")
        for vertex in vertices:
            if vertex not in self.graph.vertices:
                raise KeyError(f"unknown path vertex {vertex!r}")
        total = SU2Element.identity()
        for start, finish in zip(vertices, vertices[1:]):
            total = total @ self.transport(start, finish)
        return total

    def gauge_transform(self, gauges: Mapping[str, SU2Element]) -> GaugeConnection:
        if not isinstance(gauges, Mapping) or set(gauges) != set(self.graph.vertices):
            raise ValueError("a gauge transformation must specify exactly one element per vertex")
        if any(not isinstance(value, SU2Element) for value in gauges.values()):
            raise TypeError("every vertex gauge transformation must be an SU2Element")
        transformed = {
            edge: gauges[edge[0]] @ link @ gauges[edge[1]].inverse()
            for edge, link in self.links
        }
        return GaugeConnection(self.graph, transformed)

    def holonomy_is_gauge_covariant(
        self,
        path: Iterable[str],
        gauges: Mapping[str, SU2Element],
    ) -> bool:
        vertices = tuple(path)
        if not vertices:
            raise ValueError("a holonomy path must contain at least one vertex")
        transformed = self.gauge_transform(gauges)
        expected = (
            gauges[vertices[0]] @ self.holonomy(vertices) @ gauges[vertices[-1]].inverse()
        )
        return transformed.holonomy(vertices) == expected
