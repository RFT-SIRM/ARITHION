"""Composable algebraic signatures with explicit law-evidence profiles.

Operations are executable. Laws are separate declarations. A successful
finite test is never upgraded to a universal proof by this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Generic, Iterable, TypeVar

from arithion.algebra.laws import (
    ABELIAN_GROUP_LAWS,
    COMMUTATIVE_MONOID_LAWS,
    GROUP_LAWS,
    MONOID_LAWS,
    RING_LAWS,
    SEMIRING_LAWS,
    SEMIGROUP_LAWS,
    FiniteLawCheck,
    LawProfile,
)

T = TypeVar("T")


def _check_type(element_type: type, value: T, structure_name: str) -> None:
    if not isinstance(value, element_type):
        raise TypeError(
            f"{structure_name} expects {element_type.__name__}, "
            f"received {type(value).__name__}"
        )


@dataclass(frozen=True)
class SemigroupStructure(Generic[T]):
    name: str
    element_type: type
    operation: Callable[[T, T], T]
    laws: LawProfile

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("semigroup name must be non-empty")
        if not callable(self.operation):
            raise TypeError("semigroup operation must be callable")
        self.laws.require(SEMIGROUP_LAWS)

    def combine(self, left: T, right: T) -> T:
        _check_type(self.element_type, left, self.name)
        _check_type(self.element_type, right, self.name)
        result = self.operation(left, right)
        _check_type(self.element_type, result, self.name)
        return result


@dataclass(frozen=True)
class MonoidStructure(Generic[T]):
    semigroup: SemigroupStructure[T]
    identity: T
    laws: LawProfile

    def __post_init__(self) -> None:
        _check_type(self.semigroup.element_type, self.identity, self.semigroup.name)
        self.laws.require(MONOID_LAWS)

    @property
    def name(self) -> str:
        return self.semigroup.name

    @property
    def element_type(self) -> type:
        return self.semigroup.element_type

    def combine(self, left: T, right: T) -> T:
        return self.semigroup.combine(left, right)


@dataclass(frozen=True)
class CommutativeMonoidStructure(Generic[T]):
    monoid: MonoidStructure[T]
    laws: LawProfile

    def __post_init__(self) -> None:
        self.laws.require(COMMUTATIVE_MONOID_LAWS)

    @property
    def name(self) -> str:
        return self.monoid.name

    @property
    def element_type(self) -> type:
        return self.monoid.element_type

    @property
    def identity(self) -> T:
        return self.monoid.identity

    def combine(self, left: T, right: T) -> T:
        return self.monoid.combine(left, right)


@dataclass(frozen=True)
class SemiringStructure(Generic[T]):
    name: str
    element_type: type
    additive_monoid: CommutativeMonoidStructure[T]
    multiplicative_monoid: MonoidStructure[T]
    zero: T
    one: T
    laws: LawProfile

    def __post_init__(self) -> None:
        if self.additive_monoid.element_type is not self.element_type:
            raise TypeError("additive monoid carrier differs from semiring carrier")
        if self.multiplicative_monoid.element_type is not self.element_type:
            raise TypeError("multiplicative monoid carrier differs from semiring carrier")
        _check_type(self.element_type, self.zero, self.name)
        _check_type(self.element_type, self.one, self.name)
        if self.zero != self.additive_monoid.identity:
            raise ValueError("semiring zero must be the additive identity")
        if self.one != self.multiplicative_monoid.identity:
            raise ValueError("semiring one must be the multiplicative identity")
        self.laws.require(SEMIRING_LAWS)

    def add(self, left: T, right: T) -> T:
        return self.additive_monoid.combine(left, right)

    def multiply(self, left: T, right: T) -> T:
        return self.multiplicative_monoid.combine(left, right)


@dataclass(frozen=True)
class GroupStructure(Generic[T]):
    monoid: MonoidStructure[T]
    inverse_operation: Callable[[T], T]
    laws: LawProfile

    def __post_init__(self) -> None:
        self.laws.require(GROUP_LAWS)

    @property
    def name(self) -> str:
        return self.monoid.name

    @property
    def element_type(self) -> type:
        return self.monoid.element_type

    def combine(self, left: T, right: T) -> T:
        return self.monoid.combine(left, right)

    def inverse(self, value: T) -> T:
        _check_type(self.element_type, value, self.name)
        result = self.inverse_operation(value)
        _check_type(self.element_type, result, self.name)
        return result


@dataclass(frozen=True)
class AbelianGroupStructure(Generic[T]):
    group: GroupStructure[T]
    laws: LawProfile

    def __post_init__(self) -> None:
        self.laws.require(ABELIAN_GROUP_LAWS)

    @property
    def identity(self) -> T:
        return self.group.monoid.identity


@dataclass(frozen=True)
class RingStructure(Generic[T]):
    name: str
    element_type: type
    additive_group: AbelianGroupStructure[T]
    multiplicative_monoid: MonoidStructure[T]
    zero: T
    one: T
    laws: LawProfile

    def __post_init__(self) -> None:
        if self.additive_group.group.element_type is not self.element_type:
            raise TypeError("additive group carrier differs from ring carrier")
        if self.multiplicative_monoid.element_type is not self.element_type:
            raise TypeError("multiplicative monoid carrier differs from ring carrier")
        _check_type(self.element_type, self.zero, self.name)
        _check_type(self.element_type, self.one, self.name)
        if self.zero != self.additive_group.identity:
            raise ValueError("ring zero must be the additive identity")
        if self.one != self.multiplicative_monoid.identity:
            raise ValueError("ring one must be the multiplicative identity")
        self.laws.require(RING_LAWS)

    def add(self, left: T, right: T) -> T:
        return self.additive_group.group.combine(left, right)

    def multiply(self, left: T, right: T) -> T:
        return self.multiplicative_monoid.combine(left, right)

    def negate(self, value: T) -> T:
        return self.additive_group.group.inverse(value)

    def subtract(self, left: T, right: T) -> T:
        return self.add(left, self.negate(right))


def check_group_laws(
    group: GroupStructure[T], samples: Iterable[T]
) -> tuple[FiniteLawCheck, ...]:
    """Finite regression checks for a group operation; never a group proof."""
    values: list[T] = [group.monoid.identity]
    for sample in samples:
        _check_type(group.element_type, sample, group.name)
        if not any(sample == value for value in values):
            values.append(sample)
    identity = group.monoid.identity
    return (
        FiniteLawCheck(
            "op.associative",
            all(
                group.combine(group.combine(a, b), c)
                == group.combine(a, group.combine(b, c))
                for a in values for b in values for c in values
            ),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "identity.left",
            all(group.combine(identity, a) == a for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "identity.right",
            all(group.combine(a, identity) == a for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "inverse.left",
            all(group.combine(group.inverse(a), a) == identity for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "inverse.right",
            all(group.combine(a, group.inverse(a)) == identity for a in values),
            len(values),
        ),
    )


def check_semiring_laws(
    semiring: SemiringStructure[T], samples: Iterable[T]
) -> tuple[FiniteLawCheck, ...]:
    """Finite regression checks for a semiring, without additive inverses."""
    values: list[T] = [semiring.zero, semiring.one]
    for sample in samples:
        _check_type(semiring.element_type, sample, semiring.name)
        if not any(sample == existing for existing in values):
            values.append(sample)

    checks = [
        FiniteLawCheck(
            "add.associative",
            all(semiring.add(semiring.add(a, b), c) == semiring.add(a, semiring.add(b, c))
                for a in values for b in values for c in values),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "add.commutative",
            all(semiring.add(a, b) == semiring.add(b, a) for a in values for b in values),
            len(values) ** 2,
        ),
        FiniteLawCheck(
            "add.identity",
            all(semiring.add(a, semiring.zero) == a for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "mul.associative",
            all(semiring.multiply(semiring.multiply(a, b), c)
                == semiring.multiply(a, semiring.multiply(b, c))
                for a in values for b in values for c in values),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "mul.identity.left",
            all(semiring.multiply(semiring.one, a) == a for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "mul.identity.right",
            all(semiring.multiply(a, semiring.one) == a for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "mul.distributive_left",
            all(semiring.multiply(a, semiring.add(b, c))
                == semiring.add(semiring.multiply(a, b), semiring.multiply(a, c))
                for a in values for b in values for c in values),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "mul.distributive_right",
            all(semiring.multiply(semiring.add(a, b), c)
                == semiring.add(semiring.multiply(a, c), semiring.multiply(b, c))
                for a in values for b in values for c in values),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "mul.zero_absorbing_left",
            all(semiring.multiply(semiring.zero, a) == semiring.zero for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "mul.zero_absorbing_right",
            all(semiring.multiply(a, semiring.zero) == semiring.zero for a in values),
            len(values),
        ),
    ]
    return tuple(checks)


def check_ring_laws(
    ring: RingStructure[T], samples: Iterable[T]
) -> tuple[FiniteLawCheck, ...]:
    """Finite regression checks for a ring model, including noncommutative rings."""
    values: list[T] = [ring.zero, ring.one]
    for sample in samples:
        _check_type(ring.element_type, sample, ring.name)
        if not any(sample == existing for existing in values):
            values.append(sample)

    checks = list(check_group_laws(ring.additive_group.group, values))
    checks.append(FiniteLawCheck(
        "add.commutative",
        all(ring.add(a, b) == ring.add(b, a) for a in values for b in values),
        len(values) ** 2,
    ))
    checks.extend((
        FiniteLawCheck(
            "mul.associative",
            all(
                ring.multiply(ring.multiply(a, b), c)
                == ring.multiply(a, ring.multiply(b, c))
                for a in values for b in values for c in values
            ),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "mul.identity.left",
            all(ring.multiply(ring.one, a) == a for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "mul.identity.right",
            all(ring.multiply(a, ring.one) == a for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "mul.distributive_left",
            all(
                ring.multiply(a, ring.add(b, c))
                == ring.add(ring.multiply(a, b), ring.multiply(a, c))
                for a in values for b in values for c in values
            ),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "mul.distributive_right",
            all(
                ring.multiply(ring.add(a, b), c)
                == ring.add(ring.multiply(a, c), ring.multiply(b, c))
                for a in values for b in values for c in values
            ),
            len(values) ** 3,
        ),
        FiniteLawCheck(
            "mul.zero_absorbing_left",
            all(ring.multiply(ring.zero, a) == ring.zero for a in values),
            len(values),
        ),
        FiniteLawCheck(
            "mul.zero_absorbing_right",
            all(ring.multiply(a, ring.zero) == ring.zero for a in values),
            len(values),
        ),
    ))
    return tuple(checks)
