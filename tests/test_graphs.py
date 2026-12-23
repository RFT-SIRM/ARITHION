from fractions import Fraction
import unittest

from arithion.domains.matrix import Matrix
from arithion.geometry import FiniteGraph, is_local_matrix


class FiniteGraphTests(unittest.TestCase):
    def setUp(self):
        self.graph = FiniteGraph(("a", "b", "c", "d"), (("a", "b"), ("b", "c")))

    def test_neighbors_degrees_components_and_shortest_path(self):
        self.assertEqual(self.graph.neighbors("b"), ("a", "c"))
        self.assertEqual(self.graph.degree("b"), 2)
        self.assertEqual(self.graph.connected_components(), (("a", "b", "c"), ("d",)))
        self.assertEqual(self.graph.shortest_path("a", "c"), ("a", "b", "c"))
        self.assertIsNone(self.graph.shortest_path("a", "d"))
        self.assertEqual(self.graph.distance("a", "c"), 2)

    def test_induced_subgraph_and_boundaries(self):
        induced = self.graph.induced_subgraph(("a", "b", "d"))
        self.assertEqual(induced.vertices, ("a", "b", "d"))
        self.assertEqual(induced.edges, (("a", "b"),))
        self.assertEqual(self.graph.vertex_boundary(("a", "b")), ("b",))
        self.assertEqual(self.graph.exterior_boundary(("a", "b")), ("c",))

    def test_laplacian_is_exact_and_ordered(self):
        self.assertEqual(
            self.graph.laplacian(),
            Matrix(((1, -1, 0, 0), (-1, 2, -1, 0),
                    (0, -1, 1, 0), (0, 0, 0, 0))),
        )

    def test_locality_uses_graph_distance(self):
        local = Matrix(((Fraction(1), Fraction(2), Fraction(0), Fraction(0)),
                        (Fraction(2), Fraction(1), Fraction(3), Fraction(0)),
                        (Fraction(0), Fraction(3), Fraction(1), Fraction(0)),
                        (Fraction(0), Fraction(0), Fraction(0), Fraction(1))))
        nonlocal_matrix = Matrix(((Fraction(1), Fraction(0), Fraction(1), Fraction(0)),
                                  (Fraction(0), Fraction(1), Fraction(0), Fraction(0)),
                                  (Fraction(0), Fraction(0), Fraction(1), Fraction(0)),
                                  (Fraction(0), Fraction(0), Fraction(0), Fraction(1))))
        self.assertTrue(is_local_matrix(local, self.graph))
        self.assertFalse(is_local_matrix(nonlocal_matrix, self.graph))
        self.assertTrue(is_local_matrix(nonlocal_matrix, self.graph, radius=2))

    def test_rejects_invalid_edges(self):
        with self.assertRaises(ValueError):
            FiniteGraph(("a", "b"), (("a", "a"),))
        with self.assertRaises(ValueError):
            FiniteGraph(("a", "b"), (("a", "b"), ("b", "a")))


if __name__ == "__main__":
    unittest.main()
