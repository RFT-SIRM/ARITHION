"""Small checker for closed equalities in exact rational arithmetic.

The kernel is intentionally independent of Arithion's evaluator, typed IR,
core serializer, matrix layer, and algebraic-law registry. Its only semantic
primitives are Python integers, gcd, and the closed rational-expression rules
specified in spec/proof-kernel-v0.1.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import gcd
from typing import TypeAlias

MAX_INTEGER_DIGITS = 4096
MAX_TREE_DEPTH = 96
MAX_CHECK_NODES = 20_000


class ProofCheckError(ValueError):
    """A proof object is malformed, out of bounds, or does not prove its claim."""


_MAX_INTEGER_ABS = 10 ** MAX_INTEGER_DIGITS


def _bounded_integer(value: int, label: str) -> None:
    if type(value) is not int:
        raise ProofCheckError(f"{label} must be an integer, not {type(value).__name__}")
    # Compare directly with an integer bound. Converting an attacker-supplied
    # large integer to decimal text is itself subject to Python's global
    # int-to-string limit and can leak an unrelated ValueError.
    if abs(value) >= _MAX_INTEGER_ABS:
        raise ProofCheckError(f"{label} exceeds the {MAX_INTEGER_DIGITS}-digit limit")


@dataclass(frozen=True)
class Rational:
    """Canonical rational number: reduced numerator over positive denominator."""

    numerator: int
    denominator: int = 1

    def __post_init__(self) -> None:
        _bounded_integer(self.numerator, "rational numerator")
        _bounded_integer(self.denominator, "rational denominator")
        if self.denominator <= 0:
            raise ProofCheckError("rational denominator must be positive")
        if gcd(abs(self.numerator), self.denominator) != 1:
            raise ProofCheckError("rational value must be in reduced canonical form")


def _make_rational(numerator: int, denominator: int) -> Rational:
    if type(numerator) is not int or type(denominator) is not int:
        raise ProofCheckError("rational arithmetic requires integer components")
    if denominator == 0:
        raise ProofCheckError("division by zero in rational normalization")
    if denominator < 0:
        numerator, denominator = -numerator, -denominator
    common = gcd(abs(numerator), denominator)
    numerator //= common
    denominator //= common
    return Rational(numerator, denominator)


def _add(left: Rational, right: Rational) -> Rational:
    common = gcd(left.denominator, right.denominator)
    numerator = (
        left.numerator * (right.denominator // common)
        + right.numerator * (left.denominator // common)
    )
    denominator = (left.denominator // common) * right.denominator
    return _make_rational(numerator, denominator)


def _multiply(left: Rational, right: Rational) -> Rational:
    # Cross-cancellation limits intermediate integer growth.
    g1 = gcd(abs(left.numerator), right.denominator)
    g2 = gcd(abs(right.numerator), left.denominator)
    numerator = (left.numerator // g1) * (right.numerator // g2)
    denominator = (left.denominator // g2) * (right.denominator // g1)
    return Rational(numerator, denominator)


def _negate(value: Rational) -> Rational:
    return Rational(-value.numerator, value.denominator)


class QExpr:
    """Marker base for the closed rational expression fragment."""


@dataclass(frozen=True)
class QConst(QExpr):
    value: Rational


@dataclass(frozen=True)
class QAdd(QExpr):
    left: QExpr
    right: QExpr


@dataclass(frozen=True)
class QMul(QExpr):
    left: QExpr
    right: QExpr


@dataclass(frozen=True)
class QNeg(QExpr):
    value: QExpr


@dataclass(frozen=True)
class Equality:
    left: QExpr
    right: QExpr


class Proof:
    """Marker base for rational-equality proof objects."""


@dataclass(frozen=True)
class Refl(Proof):
    expression: QExpr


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
    """Checked exact-computation certificate for a closed rational equality."""

    left: QExpr
    right: QExpr
    normal_form: Rational


QProof: TypeAlias = Refl | Symm | Trans | CongrAdd | CongrMul | CongrNeg | Normalize


@dataclass
class _Budget:
    count: int = 0

    def visit(self, depth: int, label: str) -> None:
        if depth > MAX_TREE_DEPTH:
            raise ProofCheckError(f"{label} exceeds the maximum depth {MAX_TREE_DEPTH}")
        self.count += 1
        if self.count > MAX_CHECK_NODES:
            raise ProofCheckError(f"proof exceeds the maximum node budget {MAX_CHECK_NODES}")


def _evaluate_expression(expression: QExpr, budget: _Budget, depth: int = 0) -> Rational:
    budget.visit(depth, "rational expression")
    if type(expression) is QConst:
        if type(expression.value) is not Rational:
            raise ProofCheckError("rational constant must contain a canonical Rational")
        # Re-check fields so object-level mutation or forged instances cannot bypass the kernel.
        _bounded_integer(expression.value.numerator, "rational numerator")
        _bounded_integer(expression.value.denominator, "rational denominator")
        if expression.value.denominator <= 0:
            raise ProofCheckError("rational denominator must be positive")
        if gcd(abs(expression.value.numerator), expression.value.denominator) != 1:
            raise ProofCheckError("rational constant is not canonical")
        return expression.value
    if type(expression) is QAdd:
        left = _evaluate_expression(expression.left, budget, depth + 1)
        right = _evaluate_expression(expression.right, budget, depth + 1)
        return _add(left, right)
    if type(expression) is QMul:
        left = _evaluate_expression(expression.left, budget, depth + 1)
        right = _evaluate_expression(expression.right, budget, depth + 1)
        return _multiply(left, right)
    if type(expression) is QNeg:
        return _negate(_evaluate_expression(expression.value, budget, depth + 1))
    raise ProofCheckError(f"unsupported rational expression node {type(expression).__name__}")


def _check_proof(proof: Proof, budget: _Budget, depth: int = 0) -> Equality:
    budget.visit(depth, "proof")
    if type(proof) is Refl:
        _evaluate_expression(proof.expression, budget)
        return Equality(proof.expression, proof.expression)
    if type(proof) is Symm:
        equality = _check_proof(proof.proof, budget, depth + 1)
        return Equality(equality.right, equality.left)
    if type(proof) is Trans:
        first = _check_proof(proof.first, budget, depth + 1)
        second = _check_proof(proof.second, budget, depth + 1)
        if first.right != second.left:
            raise ProofCheckError("transitivity middle expressions do not match syntactically")
        return Equality(first.left, second.right)
    if type(proof) is CongrAdd:
        left = _check_proof(proof.left, budget, depth + 1)
        right = _check_proof(proof.right, budget, depth + 1)
        return Equality(QAdd(left.left, right.left), QAdd(left.right, right.right))
    if type(proof) is CongrMul:
        left = _check_proof(proof.left, budget, depth + 1)
        right = _check_proof(proof.right, budget, depth + 1)
        return Equality(QMul(left.left, right.left), QMul(left.right, right.right))
    if type(proof) is CongrNeg:
        equality = _check_proof(proof.proof, budget, depth + 1)
        return Equality(QNeg(equality.left), QNeg(equality.right))
    if type(proof) is Normalize:
        left_value = _evaluate_expression(proof.left, budget)
        right_value = _evaluate_expression(proof.right, budget)
        if type(proof.normal_form) is not Rational:
            raise ProofCheckError("normalization certificate must contain a Rational")
        _bounded_integer(proof.normal_form.numerator, "certificate numerator")
        _bounded_integer(proof.normal_form.denominator, "certificate denominator")
        if proof.normal_form.denominator <= 0:
            raise ProofCheckError("certificate denominator must be positive")
        if gcd(abs(proof.normal_form.numerator), proof.normal_form.denominator) != 1:
            raise ProofCheckError("certificate normal form is not canonical")
        if left_value != right_value:
            raise ProofCheckError("rational normalization found unequal expressions")
        if left_value != proof.normal_form:
            raise ProofCheckError("normalization certificate does not match the computed normal form")
        return Equality(proof.left, proof.right)
    raise ProofCheckError(f"unsupported proof rule {type(proof).__name__}")


def check_proof(proof: Proof) -> Equality:
    """Check a proof object and return the exact equality it establishes.

    This function does not call or import the executable evaluator or core
    type checker. The accepted proof rules are fully enumerated above.
    """
    budget = _Budget()
    try:
        result = _check_proof(proof, budget)
        # Check the final proposition too: repeated congruence must not build an
        # expression deeper or larger than the kernel's public resource limits.
        _evaluate_expression(result.left, budget)
        _evaluate_expression(result.right, budget)
        return result
    except ProofCheckError:
        raise
    except (AttributeError, RecursionError, TypeError, ValueError, OverflowError) as exc:
        raise ProofCheckError(f"malformed or out-of-bounds proof object: {exc}") from exc
