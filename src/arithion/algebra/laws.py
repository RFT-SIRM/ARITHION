"""Explicit evidence records for algebraic laws.

Finite tests are deliberately not promoted to universal proofs. The current
runtime has no proof kernel, so it cannot mint FORMALLY_PROVED evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class EvidenceStatus(str, Enum):
    ASSUMED = "ASSUMED"
    FINITE_TESTED = "FINITE_TESTED"
    OPEN = "OPEN"


@dataclass(frozen=True)
class LawEvidence:
    law_id: str
    status: EvidenceStatus
    basis: str

    def __post_init__(self) -> None:
        if not self.law_id.strip():
            raise ValueError("law_id must be non-empty")
        if not isinstance(self.status, EvidenceStatus):
            raise TypeError("law status must be an EvidenceStatus value")
        if not self.basis.strip():
            raise ValueError("law evidence must state its basis")


@dataclass(frozen=True)
class LawProfile:
    """A complete inventory of law obligations and their current evidence."""

    claims: tuple[LawEvidence, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.claims, (tuple, list)):
            raise TypeError("law profile claims must be a tuple or list")
        claims = tuple(self.claims)
        if any(not isinstance(claim, LawEvidence) for claim in claims):
            raise TypeError("law profile entries must be LawEvidence values")
        ids = [claim.law_id for claim in claims]
        if len(ids) != len(set(ids)):
            raise ValueError("a law profile cannot contain duplicate law identifiers")
        object.__setattr__(self, "claims", claims)

    def require(self, law_ids: tuple[str, ...]) -> None:
        present = {claim.law_id for claim in self.claims}
        missing = sorted(set(law_ids) - present)
        if missing:
            raise ValueError(f"law profile is incomplete; missing: {', '.join(missing)}")

    def status_of(self, law_id: str) -> EvidenceStatus:
        for claim in self.claims:
            if claim.law_id == law_id:
                return claim.status
        raise KeyError(law_id)

    @property
    def assumed_laws(self) -> tuple[str, ...]:
        return tuple(c.law_id for c in self.claims if c.status is EvidenceStatus.ASSUMED)

    @property
    def open_laws(self) -> tuple[str, ...]:
        return tuple(c.law_id for c in self.claims if c.status is EvidenceStatus.OPEN)


# Law identifiers are split by structure so a noncommutative group or ring
# does not accidentally inherit a commutativity requirement.
SEMIGROUP_LAWS = ("op.associative",)
MONOID_LAWS = ("identity.left", "identity.right")
COMMUTATIVE_MONOID_LAWS = ("add.commutative",)
GROUP_LAWS = ("inverse.left", "inverse.right")
ABELIAN_GROUP_LAWS = COMMUTATIVE_MONOID_LAWS
SEMIRING_LAWS = (
    "mul.distributive_left",
    "mul.distributive_right",
    "mul.zero_absorbing_left",
    "mul.zero_absorbing_right",
)
RING_LAWS = SEMIRING_LAWS
FIELD_LAWS = ("mul.commutative", "mul.inverse_nonzero", "field.zero_ne_one")


@dataclass(frozen=True)
class FiniteLawCheck:
    law_id: str
    passed: bool
    cases_checked: int
    scope: str = "finite sample only; not a universal proof"
    status: EvidenceStatus = EvidenceStatus.FINITE_TESTED

    def __post_init__(self) -> None:
        if not self.law_id.strip():
            raise ValueError("law_id must be non-empty")
        if not isinstance(self.status, EvidenceStatus):
            raise TypeError("finite-check status must be an EvidenceStatus value")
        if self.status is not EvidenceStatus.FINITE_TESTED:
            raise ValueError("finite law checks must retain FINITE_TESTED status")
        if not isinstance(self.passed, bool):
            raise TypeError("passed must be a bool")
        if self.cases_checked < 0:
            raise ValueError("cases_checked cannot be negative")
