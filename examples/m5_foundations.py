"""Exact finite mathematical-library examples for milestone M5."""

from fractions import Fraction as Q

from arithion.algebra.finite_groups import cyclic_group, symmetric_group
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.matrix import Matrix
from arithion.geometry import FiniteGraph, FiniteSimplicialComplex
from arithion.gauge import GaugeConnection, SU2Element
from arithion.operators import (
    GluingTree, LocalOperator, OperatorPatch, recursive_boundary_response,
)


def main() -> None:
    graph = FiniteGraph(("a", "b", "c"), (("a", "b"), ("b", "c")))
    complex_ = FiniteSimplicialComplex((("a", "b"), ("b", "c")))
    c3, s3 = cyclic_group(3), symmetric_group(3)

    link = SU2Element.from_parameters(QI(Q(3, 5)), QI(0, Q(4, 5)))
    connection = GaugeConnection(graph, {
        ("a", "b"): link, ("b", "c"): link.inverse(),
    })
    path_holonomy = connection.holonomy(("a", "b", "c"))

    operator = Matrix(((Q(2), Q(-1), Q(0)),
                       (Q(-1), Q(3), Q(-1)),
                       (Q(0), Q(-1), Q(2))))
    response = LocalOperator(graph, operator).boundary_response(("b",))

    left = OperatorPatch(("a", "s"), ("a", "s"),
                         Matrix(((Q(2), Q(-1)), (Q(-1), Q(2)))))
    right = OperatorPatch(("s", "c"), ("s", "c"),
                          Matrix(((Q(3), Q(-1)), (Q(-1), Q(4)))))
    glued = recursive_boundary_response(GluingTree(left, right, ("s",)))

    checks = {
        "simplicial_boundary_squared_zero": complex_.boundary_squared_is_zero(),
        "cyclic_group_order_and_abelian": len(c3.elements) == 3 and c3.is_abelian,
        "symmetric_group_noncommutative": len(s3.elements) == 6 and not s3.is_abelian,
        "ordered_gauge_holonomy_is_exact_su2": isinstance(path_holonomy, SU2Element),
        "local_operator_boundary_response_is_2_by_2": response.matrix.shape == (2, 2),
        "recursive_gluing_returns_boundary_operator": glued.matrix.shape == (2, 2),
    }
    for label, passed in checks.items():
        print(f"{label}: {'PASS' if passed else 'FAIL'}")
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
