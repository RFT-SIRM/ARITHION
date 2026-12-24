"""Trusted checker for conditional rational equalities, kernel v0.2.

This is a separately versioned extension of proof_kernel.py. It imports no
Arithion evaluator, serializer, v0.1 checker, or algebraic-law registry.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import gcd
import re
from typing import TypeAlias

MAX_INTEGER_DIGITS = 4096
MAX_TREE_DEPTH = 96
MAX_CHECK_NODES = 20_000
MAX_VARIABLES = 4_096
MAX_VARIABLE_NAME_LENGTH = 128
KERNEL_ID = "arithion-q-equality/0.2"
_MAX_INTEGER_ABS = 10 ** MAX_INTEGER_DIGITS
_VARIABLE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}\Z")


class ProofCheckError(ValueError):
    """A malformed, out-of-bounds, or invalid conditional proof."""


@dataclass(frozen=True)
class Rational:
    numerator: int
    denominator: int = 1

    def __post_init__(self) -> None:
        _check_integer(self.numerator, "rational numerator")
        _check_integer(self.denominator, "rational denominator")
        if self.denominator <= 0:
            raise ProofCheckError("rational denominator must be positive")
        if gcd(abs(self.numerator), self.denominator) != 1:
            raise ProofCheckError("rational value must be reduced and canonical")


def _check_integer(value: int, label: str) -> None:
    if type(value) is not int:
        raise ProofCheckError(f"{label} must be an integer")
    if abs(value) >= _MAX_INTEGER_ABS:
        raise ProofCheckError(f"{label} exceeds the {MAX_INTEGER_DIGITS}-digit limit")


def _make_rational(numerator: int, denominator: int) -> Rational:
    if type(numerator) is not int or type(denominator) is not int:
        raise ProofCheckError("rational arithmetic requires integer components")
    if denominator == 0:
        raise ProofCheckError("division by zero in rational arithmetic")
    if denominator < 0:
        numerator, denominator = -numerator, -denominator
    common = gcd(abs(numerator), denominator)
    return Rational(numerator // common, denominator // common)


def _add(left: Rational, right: Rational) -> Rational:
    common = gcd(left.denominator, right.denominator)
    numerator = (
        left.numerator * (right.denominator // common)
        + right.numerator * (left.denominator // common)
    )
    denominator = (left.denominator // common) * right.denominator
    return _make_rational(numerator, denominator)


def _multiply(left: Rational, right: Rational) -> Rational:
    g1 = gcd(abs(left.numerator), right.denominator)
    g2 = gcd(abs(right.numerator), left.denominator)
    numerator = (left.numerator // g1) * (right.numerator // g2)
    denominator = (left.denominator // g2) * (right.denominator // g1)
    return Rational(numerator, denominator)


def _negate(value: Rational) -> Rational:
    return Rational(-value.numerator, value.denominator)


class Expr:
    """Marker base for the v0.2 rational-expression syntax."""


@dataclass(frozen=True)
class QConst(Expr):
    value: Rational


@dataclass(frozen=True)
class QVar(Expr):
    index: int


@dataclass(frozen=True)
class QAdd(Expr):
    left: Expr
    right: Expr


@dataclass(frozen=True)
class QMul(Expr):
    left: Expr
    right: Expr


@dataclass(frozen=True)
class QNeg(Expr):
    value: Expr


@dataclass(frozen=True)
class Equality:
    left: Expr
    right: Expr


@dataclass(frozen=True)
class ProofContext:
    """Canonical variable table and ordered equality assumptions."""

    variables: tuple[str, ...] = ()
    assumptions: tuple[Equality, ...] = ()


class Proof:
    """Marker base for the v0.2 derivation syntax."""


@dataclass(frozen=True)
class Refl(Proof):
    expression: Expr


@dataclass(frozen=True)
class Assume(Proof):
    index: int


@dataclass(frozen=True)
class Symm(Proof):
    proof: Proof


@dataclass(frozen=True)
class Trans(Proof):
    first: Proof
    second: Proof


@dataclass(frozen=True)
class CongrAdd(Proof):
    left: Proof
    right: Proof


@dataclass(frozen=True)
class CongrMul(Proof):
    left: Proof
    right: Proof


@dataclass(frozen=True)
class CongrNeg(Proof):
    proof: Proof


@dataclass(frozen=True)
class Normalize(Proof):
    left: Expr
    right: Expr
    normal_form: Rational


QProof: TypeAlias = Refl | Assume | Symm | Trans | CongrAdd | CongrMul | CongrNeg | Normalize


@dataclass
class _Budget:
    count: int = 0

    def visit(self, depth: int, label: str) -> None:
        if depth > MAX_TREE_DEPTH:
            raise ProofCheckError(f"{label} exceeds maximum depth {MAX_TREE_DEPTH}")
        self.count += 1
        if self.count > MAX_CHECK_NODES:
            raise ProofCheckError(f"combined node budget exceeds {MAX_CHECK_NODES}")


def _validate_rational(value: Rational, label: str) -> None:
    if type(value) is not Rational:
        raise ProofCheckError(f"{label} must be a v0.2 Rational")
    _check_integer(value.numerator, f"{label} numerator")
    _check_integer(value.denominator, f"{label} denominator")
    if value.denominator <= 0:
        raise ProofCheckError(f"{label} denominator must be positive")
    if gcd(abs(value.numerator), value.denominator) != 1:
        raise ProofCheckError(f"{label} is not reduced and canonical")


def _validate_expression(
    expression: Expr,
    variable_count: int,
    budget: _Budget,
    depth: int = 0,
) -> None:
    budget.visit(depth, "expression")
    if type(expression) is QConst:
        _validate_rational(expression.value, "rational constant")
        return
    if type(expression) is QVar:
        if type(expression.index) is not int:
            raise ProofCheckError("variable index must be an integer, not Boolean")
        if expression.index < 0 or expression.index >= variable_count:
            raise ProofCheckError("variable index is outside the variable table")
        return
    if type(expression) is QAdd or type(expression) is QMul:
        _validate_expression(expression.left, variable_count, budget, depth + 1)
        _validate_expression(expression.right, variable_count, budget, depth + 1)
        return
    if type(expression) is QNeg:
        _validate_expression(expression.value, variable_count, budget, depth + 1)
        return
    raise ProofCheckError(f"unsupported expression node {type(expression).__name__}")


def _validate_context(context: ProofContext, budget: _Budget) -> None:
    if type(context) is not ProofContext:
        raise ProofCheckError("context must be a ProofContext")
    if type(context.variables) is not tuple:
        raise ProofCheckError("variable table must be an immutable tuple")
    if len(context.variables) > MAX_VARIABLES:
        raise ProofCheckError(f"variable table exceeds {MAX_VARIABLES} entries")
    previous = None
    for name in context.variables:
        if not isinstance(name, str) or _VARIABLE_NAME.fullmatch(name) is None:
            raise ProofCheckError("variable names must be non-empty ASCII identifiers of at most 128 characters")
        if previous is not None and name <= previous:
            raise ProofCheckError("variable names must be unique and sorted in ascending ASCII order")
        previous = name
    if type(context.assumptions) is not tuple:
        raise ProofCheckError("assumptions must be an immutable ordered tuple")
    for assumption in context.assumptions:
        if type(assumption) is not Equality:
            raise ProofCheckError("each assumption must be an Equality")
        _validate_expression(assumption.left, len(context.variables), budget)
        _validate_expression(assumption.right, len(context.variables), budget)


def _is_closed(expression: Expr) -> bool:
    if type(expression) is QConst:
        return True
    if type(expression) is QVar:
        return False
    if type(expression) is QAdd or type(expression) is QMul:
        return _is_closed(expression.left) and _is_closed(expression.right)
    if type(expression) is QNeg:
        return _is_closed(expression.value)
    return False


def _evaluate_closed(expression: Expr) -> Rational:
    if type(expression) is QConst:
        return expression.value
    if type(expression) is QVar:
        raise ProofCheckError("normalize accepts closed expressions only")
    if type(expression) is QAdd:
        return _add(_evaluate_closed(expression.left), _evaluate_closed(expression.right))
    if type(expression) is QMul:
        return _multiply(_evaluate_closed(expression.left), _evaluate_closed(expression.right))
    if type(expression) is QNeg:
        return _negate(_evaluate_closed(expression.value))
    raise ProofCheckError(f"unsupported expression node {type(expression).__name__}")


def _check_proof(
    context: ProofContext,
    proof: Proof,
    budget: _Budget,
    depth: int = 0,
) -> Equality:
    budget.visit(depth, "proof")
    variable_count = len(context.variables)
    if type(proof) is Refl:
        _validate_expression(proof.expression, variable_count, budget, depth + 1)
        return Equality(proof.expression, proof.expression)
    if type(proof) is Assume:
        if type(proof.index) is not int:
            raise ProofCheckError("assumption index must be an integer, not Boolean")
        if proof.index < 0 or proof.index >= len(context.assumptions):
            raise ProofCheckError("assumption index is outside the ordered context")
        assumed = context.assumptions[proof.index]
        return Equality(assumed.left, assumed.right)
    if type(proof) is Symm:
        equality = _check_proof(context, proof.proof, budget, depth + 1)
        return Equality(equality.right, equality.left)
    if type(proof) is Trans:
        first = _check_proof(context, proof.first, budget, depth + 1)
        second = _check_proof(context, proof.second, budget, depth + 1)
        if first.right != second.left:
            raise ProofCheckError("transitivity middle expressions do not match syntactically")
        return Equality(first.left, second.right)
    if type(proof) is CongrAdd:
        left = _check_proof(context, proof.left, budget, depth + 1)
        right = _check_proof(context, proof.right, budget, depth + 1)
        return Equality(QAdd(left.left, right.left), QAdd(left.right, right.right))
    if type(proof) is CongrMul:
        left = _check_proof(context, proof.left, budget, depth + 1)
        right = _check_proof(context, proof.right, budget, depth + 1)
        return Equality(QMul(left.left, right.left), QMul(left.right, right.right))
    if type(proof) is CongrNeg:
        equality = _check_proof(context, proof.proof, budget, depth + 1)
        return Equality(QNeg(equality.left), QNeg(equality.right))
    if type(proof) is Normalize:
        _validate_expression(proof.left, variable_count, budget, depth + 1)
        _validate_expression(proof.right, variable_count, budget, depth + 1)
        _validate_rational(proof.normal_form, "normalization certificate")
        if not _is_closed(proof.left) or not _is_closed(proof.right):
            raise ProofCheckError("normalize accepts closed expressions only")
        left_value = _evaluate_closed(proof.left)
        right_value = _evaluate_closed(proof.right)
        if left_value != right_value:
            raise ProofCheckError("rational normalization found unequal expressions")
        if left_value != proof.normal_form:
            raise ProofCheckError("normalization certificate does not match the exact normal form")
        return Equality(proof.left, proof.right)
    raise ProofCheckError(f"unsupported proof rule {type(proof).__name__}")


def _validate_derived(equality: Equality, variable_count: int) -> None:
    # Derived endpoint trees are not attacker-supplied syntax, but congruence
    # can construct larger trees. Bound their size and depth independently.
    budget = _Budget()
    _validate_expression(equality.left, variable_count, budget)
    _validate_expression(equality.right, variable_count, budget)


def check_proof(context: ProofContext, proof: Proof) -> Equality:
    """Validate a conditional proof and return the exact derived equality.

    A result under a non-empty assumptions tuple is conditional. This function
    does not prove assumptions, decide context consistency, or discharge them.
    """
    budget = _Budget()
    try:
        _validate_context(context, budget)
        result = _check_proof(context, proof, budget)
        _validate_derived(result, len(context.variables))
        return result
    except ProofCheckError:
        raise
    except (AttributeError, RecursionError, TypeError, ValueError, OverflowError) as exc:
        raise ProofCheckError(f"malformed or out-of-bounds proof: {exc}") from exc


__all__ = [
    "KERNEL_ID", "MAX_INTEGER_DIGITS", "MAX_TREE_DEPTH", "MAX_CHECK_NODES",
    "MAX_VARIABLES", "MAX_VARIABLE_NAME_LENGTH", "ProofCheckError", "Rational",
    "Expr", "QConst", "QVar", "QAdd", "QMul", "QNeg", "Equality",
    "ProofContext", "Proof", "Refl", "Assume", "Symm", "Trans",
    "CongrAdd", "CongrMul", "CongrNeg", "Normalize", "QProof", "check_proof",
]
