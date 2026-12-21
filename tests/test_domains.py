from fractions import Fraction as Q
import unittest
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.matrix import BlockMatrix, Matrix

class ExactDomainTests(unittest.TestCase):
    def test_gaussian_rational_field_operations(self):
        z = QI(Q(3, 5), Q(4, 5))
        self.assertEqual(z * z.conjugate(), QI(1))
        self.assertEqual(z / z, QI(1))
        self.assertEqual(z + z.conjugate(), QI(Q(6, 5)))

    def test_gaussian_rational_rejects_float_and_bool(self):
        for value in (0.1, True):
            with self.assertRaises(TypeError):
                QI(value)

    def test_matrix_adjoint_identity(self):
        u = Matrix(((QI(Q(3, 5)), QI(0, Q(4, 5))),
                    (QI(0, Q(4, 5)), QI(Q(3, 5)))))
        identity = Matrix.identity(2, QI(1))
        self.assertEqual(u.conjugate_transpose() @ u, identity)

    def test_matrix_multiplication_is_associative_on_exact_matrices(self):
        a = Matrix(((Q(1), Q(2)), (Q(0), Q(1))))
        b = Matrix(((Q(2), Q(1)), (Q(1), Q(0))))
        c = Matrix(((Q(1), Q(0)), (Q(3), Q(1))))
        self.assertEqual((a @ b) @ c, a @ (b @ c))

    def test_block_flattening_laws(self):
        def m(rows):
            return Matrix([[Q(value) for value in row] for row in rows])
        a = BlockMatrix(((m([[1, 2], [0, 1]]), m([[0, 1], [1, 0]])),
                         (m([[2, 0], [0, 1]]), m([[1, 0], [3, 1]]))))
        b = BlockMatrix(((m([[1, 0], [1, 1]]), m([[2, 1], [0, 1]])),
                         (m([[0, 1], [1, 0]]), m([[1, 2], [0, 1]]))))
        self.assertEqual((a @ b).flatten(), a.flatten() @ b.flatten())
        self.assertEqual(a.block_trace(), a.flatten().trace())

if __name__ == "__main__":
    unittest.main()
