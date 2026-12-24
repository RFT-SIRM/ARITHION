from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import permutations
import unittest

from arithion.algebra import (
    AbelianGroupStructure, CommutativeMonoidStructure, EvidenceStatus,
    FieldStructure, GAUSSIAN_RATIONAL_FIELD, GroupStructure, LawEvidence,
    LawProfile, MonoidStructure, RATIONAL_FIELD, RingStructure,
    SemigroupStructure, SemiringStructure, check_field_laws,
    check_group_laws, check_ring_laws, check_semiring_laws,
)
from arithion.algebra.laws import (
    ABELIAN_GROUP_LAWS, FIELD_LAWS, GROUP_LAWS, MONOID_LAWS,
    RING_LAWS, SEMIGROUP_LAWS, SEMIRING_LAWS,
)
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.matrix import Matrix


def profile(ids):
    return LawProfile(tuple(
        LawEvidence(x, EvidenceStatus.ASSUMED, "mathematical assumption in this test model")
        for x in ids
    ))


@dataclass(frozen=True)
class F5:
    value: int

    def __post_init__(self):
        if not 0 <= self.value < 5:
            raise ValueError("invalid GF(5) representative")

    def __add__(self, other):
        return F5((self.value + other.value) % 5)

    def __mul__(self, other):
        return F5((self.value * other.value) % 5)

    def __neg__(self):
        return F5(-self.value % 5)


class AlgebraicStructureTests(unittest.TestCase):
    def test_exact_builtin_fields_on_finite_samples(self):
        for field, values in (
            (RATIONAL_FIELD, [Q(-2, 3), Q(5, 7), Q(11, 13)]),
            (GAUSSIAN_RATIONAL_FIELD, [QI(Q(3, 5), Q(4, 5)), QI(Q(1, 3), Q(-2, 7))]),
        ):
            results = check_field_laws(field, values)
            self.assertEqual(len(results), 11)
            self.assertTrue(all(x.passed for x in results))
            self.assertTrue(all(x.status is EvidenceStatus.FINITE_TESTED for x in results))
            self.assertTrue(all("not a universal proof" in x.scope for x in results))

    def test_finite_checks_do_not_upgrade_assumptions(self):
        self.assertTrue(RATIONAL_FIELD.laws.assumed_laws)
        check_field_laws(RATIONAL_FIELD, [Q(2), Q(3, 2)])
        self.assertTrue(all(
            RATIONAL_FIELD.laws.status_of(x) is EvidenceStatus.ASSUMED for x in FIELD_LAWS
        ))

    def test_generic_field_over_gf5(self):
        zero, one = F5(0), F5(1)
        add_sg = SemigroupStructure("GF5 +", F5, lambda a,b: a+b, profile(SEMIGROUP_LAWS))
        add_monoid = MonoidStructure(add_sg, zero, profile(MONOID_LAWS))
        add_group = GroupStructure(add_monoid, lambda a: -a, profile(GROUP_LAWS))
        add_abelian = AbelianGroupStructure(add_group, profile(ABELIAN_GROUP_LAWS))
        mul_sg = SemigroupStructure("GF5 *", F5, lambda a,b: a*b, profile(SEMIGROUP_LAWS))
        mul_monoid = MonoidStructure(mul_sg, one, profile(MONOID_LAWS))
        ring = RingStructure("GF(5)", F5, add_abelian, mul_monoid,
                             zero, one, profile(RING_LAWS))
        inverses = {1: 1, 2: 3, 3: 2, 4: 4}
        field = FieldStructure(
            "GF(5)", None, ring, lambda a: F5(inverses[a.value]),
            lambda a: a.value == 0, profile(FIELD_LAWS)
        )
        self.assertTrue(all(x.passed for x in check_field_laws(field, [F5(2), F5(3), F5(4)])))
        self.assertEqual(field.divide(F5(3), F5(2)), F5(4))
        self.assertIsNone(field.core_type)

    def test_boolean_semiring_has_no_additive_inverse_requirement(self):
        add_sg = SemigroupStructure("OR", bool, lambda a,b: a or b, profile(SEMIGROUP_LAWS))
        add_monoid = MonoidStructure(add_sg, False, profile(MONOID_LAWS))
        add_commutative = CommutativeMonoidStructure(
            add_monoid, profile(("add.commutative",))
        )
        mul_sg = SemigroupStructure("AND", bool, lambda a,b: a and b, profile(SEMIGROUP_LAWS))
        mul_monoid = MonoidStructure(mul_sg, True, profile(MONOID_LAWS))
        semiring = SemiringStructure(
            "Boolean semiring", bool, add_commutative, mul_monoid,
            False, True, profile(SEMIRING_LAWS)
        )
        checks = check_semiring_laws(semiring, [False, True])
        self.assertEqual(len(checks), 10)
        self.assertTrue(all(x.passed for x in checks))
        self.assertFalse(hasattr(semiring, "subtract"))

    def test_s3_group_is_noncommutative(self):
        elements = tuple(permutations(range(3)))
        identity = (0, 1, 2)

        def compose(a, b):
            return tuple(a[b[i]] for i in range(3))

        def inverse(a):
            result = [0, 0, 0]
            for i, image in enumerate(a):
                result[image] = i
            return tuple(result)

        sg = SemigroupStructure("S3", tuple, compose, profile(SEMIGROUP_LAWS))
        monoid = MonoidStructure(sg, identity, profile(MONOID_LAWS))
        group = GroupStructure(monoid, inverse, profile(GROUP_LAWS))
        self.assertTrue(all(x.passed for x in check_group_laws(group, elements)))
        a, b = (1, 0, 2), (0, 2, 1)
        self.assertNotEqual(group.combine(a,b), group.combine(b,a))

    def test_matrix_ring_is_noncommutative(self):
        zero = Matrix(((Q(0), Q(0)), (Q(0), Q(0))))
        one = Matrix(((Q(1), Q(0)), (Q(0), Q(1))))
        neg = lambda a: Matrix([[-x for x in row] for row in a.data])
        add_sg = SemigroupStructure("M2 add", Matrix, lambda a,b: a+b, profile(SEMIGROUP_LAWS))
        add_monoid = MonoidStructure(add_sg, zero, profile(MONOID_LAWS))
        add_group = GroupStructure(add_monoid, neg, profile(GROUP_LAWS))
        add_abelian = AbelianGroupStructure(add_group, profile(ABELIAN_GROUP_LAWS))
        mul_sg = SemigroupStructure("M2 mul", Matrix, lambda a,b: a@b, profile(SEMIGROUP_LAWS))
        mul_monoid = MonoidStructure(mul_sg, one, profile(MONOID_LAWS))
        ring = RingStructure("M2(Q)", Matrix, add_abelian, mul_monoid,
                             zero, one, profile(RING_LAWS))
        a = Matrix(((Q(1),Q(1)),(Q(0),Q(1))))
        b = Matrix(((Q(1),Q(0)),(Q(1),Q(1))))
        self.assertNotEqual(ring.multiply(a,b), ring.multiply(b,a))
        self.assertTrue(all(x.passed for x in check_ring_laws(ring, [a,b])))

    def test_field_rejects_zero_equal_one_and_bad_predicates(self):
        @dataclass(frozen=True)
        class Singleton:
            pass
        only = Singleton()
        add_sg = SemigroupStructure("singleton +", Singleton, lambda a,b: only, profile(SEMIGROUP_LAWS))
        add_monoid = MonoidStructure(add_sg, only, profile(MONOID_LAWS))
        add_group = GroupStructure(add_monoid, lambda a: only, profile(GROUP_LAWS))
        abelian = AbelianGroupStructure(add_group, profile(ABELIAN_GROUP_LAWS))
        mul_sg = SemigroupStructure("singleton *", Singleton, lambda a,b: only, profile(SEMIGROUP_LAWS))
        mul_monoid = MonoidStructure(mul_sg, only, profile(MONOID_LAWS))
        ring = RingStructure("zero ring", Singleton, abelian, mul_monoid,
                             only, only, profile(RING_LAWS))
        with self.assertRaisesRegex(ValueError, "zero != one"):
            FieldStructure("degenerate", None, ring, lambda a:a, lambda a:True, profile(FIELD_LAWS))
        with self.assertRaisesRegex(TypeError, "must be callable"):
            FieldStructure("bad Q", None, RATIONAL_FIELD.ring, None, None, RATIONAL_FIELD.laws)

    def test_law_profile_snapshots_mutable_claim_sequences(self):
        claim = LawEvidence(
            "op.associative", EvidenceStatus.ASSUMED, "explicit test assumption"
        )
        supplied = [claim]
        law_profile = LawProfile(supplied)
        supplied.clear()
        self.assertEqual(law_profile.claims, (claim,))
        self.assertIs(law_profile.status_of("op.associative"), EvidenceStatus.ASSUMED)

    def test_incomplete_profiles_and_untyped_status_are_rejected(self):
        with self.assertRaises(ValueError):
            SemigroupStructure("missing law", int, lambda a,b:a+b, LawProfile(()))
        with self.assertRaises(TypeError):
            LawEvidence("op.associative", "PROVED", "plain string is not evidence")


if __name__ == "__main__":
    unittest.main()
