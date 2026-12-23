import unittest

from arithion.algebra.finite_groups import FiniteGroup, cyclic_group, symmetric_group


class FiniteGroupTests(unittest.TestCase):
    def test_cyclic_groups_and_subgroups(self):
        group = cyclic_group(6)
        self.assertTrue(group.is_abelian)
        self.assertEqual(group.multiply(4, 5), 3)
        self.assertEqual(group.inverse(2), 4)
        self.assertEqual(group.generated_subgroup((2,)), (0, 2, 4))

    def test_symmetric_group_is_nonabelian_and_composition_is_ordered(self):
        group = symmetric_group(3)
        self.assertEqual(len(group.elements), 6)
        self.assertFalse(group.is_abelian)
        transposition = (1, 0, 2)
        cycle = (1, 2, 0)
        self.assertNotEqual(
            group.multiply(transposition, cycle),
            group.multiply(cycle, transposition),
        )

    def test_rejects_invalid_operation_tables(self):
        with self.assertRaises(ValueError):
            FiniteGroup((0, 1), 0, lambda a, b: a + b)
        with self.assertRaises(ValueError):
            FiniteGroup((0, 1, 2), 0, lambda a, b: (a - b) % 3 if a == b else (a + b) % 3)
        with self.assertRaises(ValueError):
            FiniteGroup((0, 1), 0, lambda a, b: (a + b) % 2 if a == b else 0)


if __name__ == "__main__":
    unittest.main()
