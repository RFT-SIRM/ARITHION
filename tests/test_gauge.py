from fractions import Fraction
import unittest

from arithion.algebra.finite_groups import FiniteGroup
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.matrix import Matrix
from arithion.geometry import FiniteGraph
from arithion.gauge import GaugeConnection, SU2Element


class GaugeTests(unittest.TestCase):
    def setUp(self):
        self.graph = FiniteGraph(("a", "b", "c"), (("a", "b"), ("b", "c")))
        rotation = SU2Element.from_parameters(QI(Fraction(3, 5)), QI(0, Fraction(4, 5)))
        phase = SU2Element.from_parameters(QI(Fraction(5, 13)), QI(Fraction(12, 13)))
        self.connection = GaugeConnection(self.graph, {
            ("a", "b"): rotation, ("b", "c"): phase,
        })

    def test_su2_identity_inverse_and_closure(self):
        identity = SU2Element.identity()
        element = self.connection.transport("a", "b")
        self.assertEqual(identity @ element, element)
        self.assertTrue((element @ element.inverse()).is_identity())
        self.assertEqual((element @ self.connection.transport("b", "c")).matrix.shape, (2, 2))

    def test_reverse_link_is_inverse_and_path_product_is_ordered(self):
        forward = self.connection.transport("a", "b")
        self.assertEqual(self.connection.transport("b", "a"), forward.inverse())
        second = self.connection.transport("b", "c")
        self.assertEqual(self.connection.holonomy(("a", "b", "c")), forward @ second)
        self.assertNotEqual(forward @ second, second @ forward)
        self.assertEqual(self.connection.holonomy(("a", "b", "a")), SU2Element.identity())

    def test_vertex_gauge_transform_has_endpoint_covariance(self):
        gauges = {
            "a": SU2Element.from_parameters(QI(Fraction(5, 13)), QI(0, Fraction(12, 13))),
            "b": SU2Element.from_parameters(QI(Fraction(3, 5)), QI(Fraction(4, 5))),
            "c": SU2Element.identity(),
        }
        self.assertTrue(self.connection.holonomy_is_gauge_covariant(("a", "b", "c"), gauges))
        self.assertTrue(self.connection.holonomy_is_gauge_covariant(
            ("a", "b", "c", "b", "a"), gauges
        ))

    def test_center_of_su2_is_a_checked_finite_subgroup(self):
        plus = SU2Element.identity()
        minus = SU2Element.from_parameters(QI(-1), QI(0))
        center = FiniteGroup((plus, minus), plus, lambda a, b: a @ b)
        self.assertTrue(center.is_abelian)
        self.assertEqual(center.inverse(minus), minus)

    def test_rejects_non_su2_matrix_and_incomplete_gauge_data(self):
        with self.assertRaises(ValueError):
            SU2Element(Matrix(((QI(1), QI(0)), (QI(0), QI(2)))))
        with self.assertRaises(ValueError):
            GaugeConnection(self.graph, {("a", "b"): SU2Element.identity()})


if __name__ == "__main__":
    unittest.main()
