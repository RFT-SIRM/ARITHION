from fractions import Fraction as Q
import unittest

from arithion.domains.matrix import Matrix
from arithion.geometry import FiniteGraph
from arithion.operators import (
    BlockOperator, LocalOperator, SingularMatrixError, inverse_exact, schur_complement,
)


class OperatorTests(unittest.TestCase):
    def test_block_operator_nonuniform_partition_and_multiplication(self):
        dense = Matrix(((Q(2), Q(1), Q(0)),
                        (Q(1), Q(3), Q(1)),
                        (Q(0), Q(1), Q(4))))
        blocks = BlockOperator.from_matrix(dense, (1, 2), (2, 1))
        self.assertEqual(blocks.flatten(), dense)
        square = BlockOperator.from_matrix(dense, (1, 2), (1, 2))
        self.assertEqual((square @ square).flatten(), dense @ dense)

    def test_exact_inverse_and_schur_complement(self):
        matrix = Matrix(((Q(2), Q(1)), (Q(1), Q(3))))
        inverse = inverse_exact(matrix)
        self.assertEqual(matrix @ inverse, Matrix.identity(2, Q(1)))
        result = schur_complement(matrix, (0,))
        self.assertEqual(result.retained_indices, (1,))
        self.assertEqual(result.matrix, Matrix(((Q(5, 2),),)))

    def test_exact_gaussian_rational_inverse(self):
        from arithion.domains.gaussian import GaussianRational as QI
        matrix = Matrix(((QI(1, 1), QI(0, 1)), (QI(0, -1), QI(2, 0))))
        inverse = inverse_exact(matrix)
        identity = Matrix.identity(2, QI(1))
        self.assertEqual(matrix @ inverse, identity)
        self.assertEqual(inverse @ matrix, identity)

    def test_schur_complement_with_multiple_boundary_dofs(self):
        matrix = Matrix(((Q(2), Q(1), Q(0)),
                         (Q(1), Q(4), Q(1)),
                         (Q(0), Q(1), Q(3))))
        result = schur_complement(matrix, (1,))
        self.assertEqual(
            result.matrix,
            Matrix(((Q(7, 4), Q(-1, 4)), (Q(-1, 4), Q(11, 4)))),
        )

    def test_singular_eliminated_block_is_rejected(self):
        # The eliminated principal block is the 1x1 zero matrix.
        with self.assertRaises(SingularMatrixError):
            schur_complement(Matrix(((Q(0), Q(1)), (Q(1), Q(1)))), (0,))

    def test_local_operator_boundary_response(self):
        graph = FiniteGraph(("left", "inside", "right"),
                            (("left", "inside"), ("inside", "right")))
        matrix = Matrix(((Q(2), Q(-1), Q(0)),
                         (Q(-1), Q(3), Q(-1)),
                         (Q(0), Q(-1), Q(2))))
        response = LocalOperator(graph, matrix).boundary_response(("inside",))
        self.assertEqual(response.boundary_vertices, ("left", "right"))
        self.assertEqual(response.matrix,
                         Matrix(((Q(5, 3), Q(-1, 3)), (Q(-1, 3), Q(5, 3)))))
        with self.assertRaises(ValueError):
            LocalOperator(graph, Matrix(((Q(1), Q(0), Q(1)),
                                         (Q(0), Q(1), Q(0)),
                                         (Q(1), Q(0), Q(1)))))


if __name__ == "__main__":
    unittest.main()
