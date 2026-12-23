"""Certified constant folding for exact rational scalar subexpressions.

Only closed scalar Add and Mul nodes over Q or Q(i) are folded. No
reassociation, commutation, approximate arithmetic, or matrix/tensor rewrite
is performed.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass, replace
from fractions import Fraction
from typing import TypeAlias

from arithion.core.checker import TypeCheckError, infer
from arithion.core.terms import (
    Add,
    Adjoint,
    ApplyFunction,
    ApplyLinearMap,
    ApplyTensorMap,
    ApplyTensorSpaceMap,
    ComposeLinearMaps,
    ComposeTensorMaps,
    ComposeTensorSpaceMaps,
    Conjugate,
    Const,
    Equal,
    Lambda,
    Let,
    Mul,
    ScaleTensorVector,
    ScaleVector,
    Term,
    TensorProductMaps,
    TensorProductVectors,
    Trace,
    Var,
    VectorIndex,
)
from arithion.core.types import GAUSSIAN_RAT, RAT
from arithion.domains.gaussian import GaussianRational

TermNode: TypeAlias = (
    Const
    | Var
    | Let
    | Lambda
    | ApplyFunction
    | Add
    | Mul
    | Equal
    | Trace
    | Conjugate
    | Adjoint
    | VectorIndex
    | ApplyLinearMap
    | ComposeLinearMaps
    | ScaleVector
    | TensorProductVectors
    | TensorProductMaps
    | ApplyTensorMap
    | ScaleTensorVector
    | ApplyTensorSpaceMap
    | ComposeTensorSpaceMaps
    | ComposeTensorMaps
)

_TERM_NODE_TYPES = (
    Const,
    Var,
    Let,
    Lambda,
    ApplyFunction,
    Add,
    Mul,
    Equal,
    Trace,
    Conjugate,
    Adjoint,
    VectorIndex,
    ApplyLinearMap,
    ComposeLinearMaps,
    ScaleVector,
    TensorProductVectors,
    TensorProductMaps,
    ApplyTensorMap,
    ScaleTensorVector,
    ApplyTensorSpaceMap,
    ComposeTensorSpaceMaps,
    ComposeTensorMaps,
)


@dataclass(frozen=True)
class RewriteCertificate:
    """A local exact rewrite, identified by its path in the evolving term."""

    path: tuple[str, ...]
    rule_id: str
    before: Add | Mul
    after: Const


@dataclass(frozen=True)
class OptimizationResult:
    term: Term
    certificates: tuple[RewriteCertificate, ...]


def _fold_rule(before: Add | Mul) -> tuple[str, Const] | None:
    if type(before.left) is not Const or type(before.right) is not Const:
        return None
    try:
        result_type = infer(before)
    except TypeCheckError:
        return None

    left = before.left.value
    right = before.right.value
    if result_type == RAT:
        if type(left) is not Fraction or type(right) is not Fraction:
            return None
        domain = "q"
    elif result_type == GAUSSIAN_RAT:
        if type(left) is not GaussianRational or type(right) is not GaussianRational:
            return None
        domain = "q-i"
    else:
        return None

    if type(before) is Add:
        rule = f"exact.scalar.add.{domain}.v1"
        value = left + right
    else:
        rule = f"exact.scalar.multiply.{domain}.v1"
        value = left * right
    return rule, Const(value, result_type)


def verify_rewrite_certificate(certificate: RewriteCertificate) -> bool:
    """Independently check one exact scalar fold without the optimizer helper."""
    if not isinstance(certificate, RewriteCertificate):
        return False
    if not isinstance(certificate.path, tuple) or any(
        not isinstance(part, str) for part in certificate.path
    ):
        return False
    before = certificate.before
    after = certificate.after
    if type(before) not in (Add, Mul) or type(after) is not Const:
        return False
    if type(before.left) is not Const or type(before.right) is not Const:
        return False

    try:
        result_type = infer(before)
    except TypeCheckError:
        return False

    left = before.left.value
    right = before.right.value
    if result_type == RAT:
        if type(left) is not Fraction or type(right) is not Fraction:
            return False
        domain = "q"
    elif result_type == GAUSSIAN_RAT:
        if type(left) is not GaussianRational or type(right) is not GaussianRational:
            return False
        domain = "q-i"
    else:
        return False

    if type(before) is Add:
        expected_rule = f"exact.scalar.add.{domain}.v1"
        expected_value = left + right
    else:
        expected_rule = f"exact.scalar.multiply.{domain}.v1"
        expected_value = left * right

    if certificate.rule_id != expected_rule:
        return False
    try:
        return (
            after.type == result_type
            and after.value == expected_value
            and infer(after) == result_type
        )
    except (TypeCheckError, TypeError, ValueError):
        return False


def _at_path(term: TermNode, path: tuple[str, ...]) -> TermNode:
    current = term
    for part in path:
        if not is_dataclass(current):
            raise ValueError("rewrite path enters a non-term node")
        current = getattr(current, part)
        if not isinstance(current, _TERM_NODE_TYPES):
            raise ValueError("rewrite path does not identify a term node")
    return current


def _replace_at_path(
    term: TermNode,
    path: tuple[str, ...],
    replacement: TermNode,
) -> TermNode:
    if not path:
        return replacement
    if not is_dataclass(term):
        raise ValueError("rewrite path enters a non-term node")
    field_name = path[0]
    child = getattr(term, field_name)
    if not isinstance(child, _TERM_NODE_TYPES):
        raise ValueError("rewrite path does not identify a term node")
    updated_child = _replace_at_path(child, path[1:], replacement)
    return replace(term, **{field_name: updated_child})


def verify_optimization(original: Term, result: OptimizationResult) -> bool:
    """Replay the ordered local certificates and check the final typed term."""
    if not isinstance(result, OptimizationResult):
        return False
    if not isinstance(result.certificates, tuple):
        return False
    try:
        original_type = infer(original)
        current = original
        for certificate in result.certificates:
            observed = _at_path(current, certificate.path)
            if observed != certificate.before:
                return False
            if not verify_rewrite_certificate(certificate):
                return False
            current = _replace_at_path(current, certificate.path, certificate.after)
        return current == result.term and infer(result.term) == original_type
    except (TypeCheckError, AttributeError, TypeError, ValueError):
        return False


def optimize_constants(term: Term) -> OptimizationResult:
    """Fold exact rational/Gaussian constant subexpressions bottom-up."""
    infer(term)
    certificates: list[RewriteCertificate] = []

    def visit(node: TermNode, path: tuple[str, ...]) -> TermNode:
        if type(node) in (Const, Var):
            return node

        updates: dict[str, TermNode] = {}
        for descriptor in fields(node):
            child = getattr(node, descriptor.name)
            if isinstance(child, _TERM_NODE_TYPES):
                updates[descriptor.name] = visit(child, path + (descriptor.name,))
        current = replace(node, **updates) if updates else node

        if type(current) in (Add, Mul):
            folded = _fold_rule(current)
            if folded is not None:
                rule_id, after = folded
                certificate = RewriteCertificate(path, rule_id, current, after)
                if not verify_rewrite_certificate(certificate):
                    raise RuntimeError("internal constant-folding certificate failed validation")
                certificates.append(certificate)
                return after
        return current

    optimized = visit(term, ())
    infer(optimized)
    result = OptimizationResult(optimized, tuple(certificates))
    if not verify_optimization(term, result):
        raise RuntimeError("constant-folding certificate sequence failed replay")
    return result
