import unittest

from arithion.geometry import FiniteSimplicialComplex
from arithion.geometry.simplicial import SimplicialBoundary


class SimplicialComplexTests(unittest.TestCase):
    def test_triangle_f_vector_euler_and_one_skeleton(self):
        complex_ = FiniteSimplicialComplex((("a", "b", "c"),))
        self.assertEqual(complex_.f_vector, (3, 3, 1))
        self.assertEqual(complex_.euler_characteristic, 1)
        self.assertEqual(len(complex_.one_skeleton().edges), 3)

    def test_boundary_orientation_and_boundary_squared(self):
        complex_ = FiniteSimplicialComplex((("a", "b", "c"),))
        d1 = complex_.boundary_operator(1)
        d2 = complex_.boundary_operator(2)
        self.assertEqual(d1.shape, (3, 3))
        self.assertEqual(d2.shape, (3, 1))
        self.assertEqual(d1.apply({("a", "b"): 1}), {("b",): 1, ("a",): -1})
        self.assertTrue(complex_.boundary_squared_is_zero())
        self.assertTrue(d1.compose(d2).is_zero)

    def test_disjoint_facets_and_declared_vertex_order(self):
        complex_ = FiniteSimplicialComplex(
            (("b", "c"), ("a",)), vertex_order=("c", "b", "a")
        )
        self.assertEqual(complex_.vertices, ("c", "b", "a"))
        self.assertEqual(complex_.f_vector, (3, 1))
        self.assertEqual(complex_.dimension, 1)
        self.assertTrue(complex_.boundary_squared_is_zero())

    def test_rejects_nonmaximal_faces_repeated_vertices_and_bad_order(self):
        with self.assertRaises(ValueError):
            FiniteSimplicialComplex((("a", "b"), ("a",)))
        with self.assertRaises(ValueError):
            FiniteSimplicialComplex((("a", "a"),))
        with self.assertRaises(ValueError):
            FiniteSimplicialComplex((("a", "b"),), vertex_order=("a",))


    def test_boundary_snapshots_mutable_basis_and_matrix_inputs(self):
        domain = [["a", "b"]]
        codomain = [["a"], ["b"]]
        entries = [[-1], [1]]
        boundary = SimplicialBoundary(1, domain, codomain, entries)
        domain[0][0] = "changed"
        codomain[0][0] = "changed"
        entries[0][0] = 99
        self.assertEqual(boundary.domain_basis, (("a", "b"),))
        self.assertEqual(boundary.codomain_basis, (("a",), ("b",)))
        self.assertEqual(boundary.entries, ((-1,), (1,)))
        self.assertEqual(
            boundary.apply({("a", "b"): 1}), {("a",): -1, ("b",): 1}
        )

if __name__ == "__main__":
    unittest.main()
