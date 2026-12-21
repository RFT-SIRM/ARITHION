"""Law-declared scalar fields used by the Arithion mathematical core.

A FieldStructure composes an additive abelian group, a multiplicative monoid,
a ring declaration, and the additional field laws. It supplies operations but
is not itself a proof that those laws hold. Q and Q(i) carry explicit ASSUMED
law records; finite checks do not upgrade that status.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Generic, Iterable, TypeVar

from arithion.algebra.laws import (
    ABELIAN_GROUP_LAWS,
    FIELD_LAWS,
    GROUP_LAWS,
    MONOID_LAWS,
    RING_LAWS,
    SEMIGROUP_LAWS,
    EvidenceStatus,
    FiniteLawCheck,
    LawEvidence,
    LawProfile,
)
from arithion.algebra.structures import (
    AbelianGroupStructure,
    GroupStructure,
    MonoidStructure,
    RingStructure,
    SemigroupStructure,
)
from arithion.core.types import GAUSSIAN_RAT, RAT, Type
from arithion.domains.gaussian import GaussianRational

T = TypeVar("T")


@dataclass(frozen=True)
class FieldStructure(Generic[T]):
    name: str
    core_type: Type | None
    ring: RingStructure[T]
    inverse_op: Callable[[T], T]
    is_zero_op: Callable[[T], bool]
    laws: LawProfile

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("field name must be non-empty")
        if self.core_type == RAT and self.ring.element_type is not Fraction:
            raise TypeError("Rat fields must use Fraction elements in the current core")
        if self.core_type == GAUSSIAN_RAT and self.ring.element_type is not GaussianRational:
            raise TypeError("GaussianRat fields must use GaussianRational elements in the current core")
        if self.core_type is not None and self.core_type not in (RAT, GAUSSIAN_RAT):
            raise TypeError("core_type must be None or a scalar type registered by the current core")
        self.laws.require(FIELD_LAWS)
        if not callable(self.inverse_op) or not callable(self.is_zero_op):
            raise TypeError("field inverse and zero predicates must be callable")
        if self.ring.zero == self.ring.one:
            raise ValueError("a field must satisfy zero != one")
        if self.is_zero_op(self.ring.one):
            raise ValueError("field one must be nonzero")

    @property
    def element_type(self) -> type:
        return self.ring.element_type

    @property
    def zero(self) -> T:
        return self.ring.zero

    @property
    def one(self) -> T:
        return self.ring.one

    def _check(self, value: T) -> None:
        if not isinstance(value, self.element_type):
            raise TypeError(
                f"{self.name} expects {self.element_type.__name__}, "
                f"received {type(value).__name__}"
            )

    def add(self, left: T, right: T) -> T:
        self._check(left)
        self._check(right)
        return self.ring.add(left, right)

    def multiply(self, left: T, right: T) -> T:
        self._check(left)
        self._check(right)
        return self.ring.multiply(left, right)

    def negate(self, value: T) -> T:
        self._check(value)
        return self.ring.negate(value)

    def subtract(self, left: T, right: T) -> T:
        return self.add(left, self.negate(right))

    def inverse(self, value: T) -> T:
        self._check(value)
        if self.is_zero_op(value):
            raise ZeroDivisionError(f"zero has no multiplicative inverse in {self.name}")
        result = self.inverse_op(value)
        self._check(result)
        return result

    def divide(self, numerator: T, denominator: T) -> T:
        return self.multiply(numerator, self.inverse(denominator))


def _profile(law_ids: tuple[str, ...], construction: str) -> LawProfile:
    return LawProfile(tuple(
        LawEvidence(
            law_id=law_id,
            status=EvidenceStatus.ASSUMED,
            basis=f"Standard mathematical construction of {construction}; not yet kernel-checked by Arithion.",
        )
        for law_id in law_ids
    ))


def _make_field(
    *,
    name: str,
    core_type: Type | None,
    element_type: type[T],
    zero: T,
    one: T,
    add: Callable[[T, T], T],
    multiply: Callable[[T, T], T],
    negate: Callable[[T], T],
    inverse: Callable[[T], T],
    is_zero: Callable[[T], bool],
    construction: str,
) -> FieldStructure[T]:
    add_semigroup = SemigroupStructure(
        f"{name} addition", element_type, add,
        _profile(SEMIGROUP_LAWS, construction),
    )
    add_monoid = MonoidStructure(
        add_semigroup, zero, _profile(MONOID_LAWS, construction)
    )
    add_group = GroupStructure(
        add_monoid, negate, _profile(GROUP_LAWS, construction)
    )
    additive_abelian_group = AbelianGroupStructure(
        add_group, _profile(ABELIAN_GROUP_LAWS, construction)
    )

    mul_semigroup = SemigroupStructure(
        f"{name} multiplication", element_type, multiply,
        _profile(SEMIGROUP_LAWS, construction),
    )
    mul_monoid = MonoidStructure(
        mul_semigroup, one, _profile(MONOID_LAWS, construction)
    )

    ring = RingStructure(
        name=name,
        element_type=element_type,
        additive_group=additive_abelian_group,
        multiplicative_monoid=mul_monoid,
        zero=zero,
        one=one,
        laws=_profile(RING_LAWS, construction),
    )
    return FieldStructure(
        name=name,
        core_type=core_type,
        ring=ring,
        inverse_op=inverse,
        is_zero_op=is_zero,
        laws=_profile(FIELD_LAWS, construction),
    )


RATIONAL_FIELD = _make_field(
    name="Q",
    core_type=RAT,
    element_type=Fraction,
    zero=Fraction(0),
    one=Fraction(1),
    add=lambda a, b: a + b,
    multiply=lambda a, b: a * b,
    negate=lambda a: -a,
    inverse=lambda a: Fraction(1, 1) / a,
    is_zero=lambda a: a == 0,
    construction="the rational numbers Q",
)

GAUSSIAN_RATIONAL_FIELD = _make_field(
    name="Q(i)",
    core_type=GAUSSIAN_RAT,
    element_type=GaussianRational,
    zero=GaussianRational(0),
    one=GaussianRational(1),
    add=lambda a, b: a + b,
    multiply=lambda a, b: a * b,
    negate=lambda a: -a,
    inverse=lambda a: GaussianRational(1) / a,
    is_zero=lambda a: not bool(a),
    construction="the Gaussian rational field Q(i)",
)


def field_for_type(core_type: Type) -> FieldStructure:
    if core_type == RAT:
        return RATIONAL_FIELD
    if core_type == GAUSSIAN_RAT:
        return GAUSSIAN_RATIONAL_FIELD
    raise TypeError(f"no scalar field is registered for core type {core_type!r}")


def check_field_laws(
    field: FieldStructure[T], samples: Iterable[T]
) -> tuple[FiniteLawCheck, ...]:
    """Check field identities on supplied finite samples only.

    The finite cartesian products are useful regression checks. They are not
    sound evidence for universally quantified field axioms.
    """
    values_list: list[T] = [field.zero, field.one]
    for sample in samples:
        field._check(sample)
        if not any(sample == existing for existing in values_list):
            values_list.append(sample)
    values = tuple(values_list)
    checks: list[FiniteLawCheck] = []

    def record(law_id: str, outcomes: list[bool]) -> None:
        checks.append(FiniteLawCheck(law_id, all(outcomes), len(outcomes)))

    record("add.associative", [
        field.add(field.add(a, b), c) == field.add(a, field.add(b, c))
        for a in values for b in values for c in values
    ])
    record("add.commutative", [
        field.add(a, b) == field.add(b, a) for a in values for b in values
    ])
    record("add.identity", [
        field.add(a, field.zero) == a and field.add(field.zero, a) == a
        for a in values
    ])
    record("add.inverse", [
        field.add(a, field.negate(a)) == field.zero for a in values
    ])
    record("mul.associative", [
        field.multiply(field.multiply(a, b), c)
        == field.multiply(a, field.multiply(b, c))
        for a in values for b in values for c in values
    ])
    record("mul.commutative", [
        field.multiply(a, b) == field.multiply(b, a)
        for a in values for b in values
    ])
    record("mul.identity", [
        field.multiply(a, field.one) == a and field.multiply(field.one, a) == a
        for a in values
    ])
    record("mul.zero_absorbing", [
        field.multiply(a, field.zero) == field.zero
        and field.multiply(field.zero, a) == field.zero
        for a in values
    ])
    record("mul.distributive_over_add", [
        field.multiply(a, field.add(b, c))
        == field.add(field.multiply(a, b), field.multiply(a, c))
        and field.multiply(field.add(a, b), c)
        == field.add(field.multiply(a, c), field.multiply(b, c))
        for a in values for b in values for c in values
    ])
    nonzero = tuple(a for a in values if not field.is_zero_op(a))
    record("mul.inverse_nonzero", [
        field.multiply(a, field.inverse(a)) == field.one
        and field.multiply(field.inverse(a), a) == field.one
        for a in nonzero
    ])
    record("field.zero_ne_one", [field.zero != field.one])
    return tuple(checks)
