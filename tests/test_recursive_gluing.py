from fractions import Fraction as Q
import unittest

from arithion.domains.matrix import Matrix
from arithion.operators import GluingTree, OperatorPatch, recursive_boundary_response


class RecursiveGluingTests(unittest.TestCase):
    def test_two_patch_gluing_and_boundary_reduction(self):
        left = OperatorPatch(
            ("a", "s"), ("a", "s"),
            Matrix(((Q(2), Q(-1)), (Q(-1), Q(2)))),
        )
        right = OperatorPatch(
            ("s", "b"), ("s", "b"),
            Matrix(((Q(3), Q(-1)), (Q(-1), Q(4)))),
        )
        tree = GluingTree(left, right, ("s",))
        assembled = tree.assemble()
        self.assertEqual(assembled.vertices, ("a", "s", "b"))
        self.assertEqual(assembled.boundary, ("a", "b"))
        self.assertEqual(
            assembled.matrix,
            Matrix(((Q(2), Q(-1), Q(0)),
                    (Q(-1), Q(5), Q(-1)),
                    (Q(0), Q(-1), Q(4)))),
        )
        response = recursive_boundary_response(tree)
        self.assertEqual(response.boundary_vertices, ("a", "b"))
        self.assertEqual(response.matrix,
                         Matrix(((Q(9, 5), Q(-1, 5)), (Q(-1, 5), Q(19, 5)))))

    def test_recursive_tree_matches_flat_assembly(self):
        first = OperatorPatch(("a", "s1"), ("a", "s1"),
                              Matrix(((Q(2), Q(-1)), (Q(-1), Q(2)))))
        second = OperatorPatch(("s1", "s2"), ("s1", "s2"),
                               Matrix(((Q(3), Q(-1)), (Q(-1), Q(3)))))
        third = OperatorPatch(("s2", "b"), ("s2", "b"),
                              Matrix(((Q(4), Q(-1)), (Q(-1), Q(5)))))
        tree = GluingTree(GluingTree(first, second, ("s1",)), third, ("s2",))
        response = recursive_boundary_response(tree)
        self.assertEqual(response.boundary_vertices, ("a", "b"))
        self.assertEqual(response.matrix.shape, (2, 2))
        self.assertEqual(response.matrix, response.matrix.conjugate_transpose())

    def test_gluing_rejects_inconsistent_interface_declarations(self):
        left = OperatorPatch(("a", "s"), ("a", "s"),
                             Matrix(((Q(1), Q(0)), (Q(0), Q(1)))))
        right = OperatorPatch(("s", "b"), ("s", "b"),
                              Matrix(((Q(1), Q(0)), (Q(0), Q(1)))))
        with self.assertRaises(ValueError):
            GluingTree(left, right, ("a",)).assemble()


    def test_patch_and_gluing_tree_snapshot_mutable_sequences(self):
        left_vertices, left_boundary = ["a", "s"], ["a", "s"]
        right_vertices, right_boundary = ["s", "b"], ["s", "b"]
        shared_vertices = ["s"]
        left = OperatorPatch(left_vertices, left_boundary,
            Matrix(((Q(2), Q(-1)), (Q(-1), Q(2)))))
        right = OperatorPatch(right_vertices, right_boundary,
            Matrix(((Q(3), Q(-1)), (Q(-1), Q(4)))))
        tree = GluingTree(left, right, shared_vertices)
        left_vertices[0] = "changed"
        left_boundary.clear()
        right_vertices[0] = "changed"
        right_boundary.clear()
        shared_vertices[0] = "changed"
        self.assertEqual(left.vertices, ("a", "s"))
        self.assertEqual(left.boundary, ("a", "s"))
        self.assertEqual(tree.shared_vertices, ("s",))
        self.assertEqual(tree.assemble().vertices, ("a", "s", "b"))

if __name__ == "__main__":
    unittest.main()
