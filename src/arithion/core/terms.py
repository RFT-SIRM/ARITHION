"""Small typed-expression language used by the executable core."""

from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from typing import Any
from arithion.core.types import Type
from arithion.domains.gaussian import GaussianRational
from arithion.domains.matrix import Matrix

@dataclass(frozen=True)
class Const:
    value: Any
    type: Type

@dataclass(frozen=True)
class Add:
    left: "Term"
    right: "Term"

@dataclass(frozen=True)
class Mul:
    left: "Term"
    right: "Term"

@dataclass(frozen=True)
class Equal:
    left: "Term"
    right: "Term"

@dataclass(frozen=True)
class Trace:
    matrix: "Term"

@dataclass(frozen=True)
class Conjugate:
    value: "Term"

@dataclass(frozen=True)
class Adjoint:
    """Conjugate transpose of a matrix expression."""
    matrix: "Term"

Term = Const | Add | Mul | Equal | Trace | Conjugate | Adjoint

def rational(value: int | Fraction) -> Const:
    from arithion.core.types import RAT
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise TypeError("rational constants require an int or Fraction; floats are not accepted")
    return Const(Fraction(value), RAT)

def gaussian(value: GaussianRational) -> Const:
    from arithion.core.types import GAUSSIAN_RAT
    return Const(value, GAUSSIAN_RAT)

def matrix(value: Matrix, element_type: Type) -> Const:
    from arithion.core.types import MatrixType
    rows, cols = value.shape
    return Const(value, MatrixType(rows, cols, element_type))
