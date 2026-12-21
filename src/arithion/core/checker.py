"""Static type checker for the initial Arithion expression core."""

from __future__ import annotations
from fractions import Fraction
from typing import Any
from arithion.core.terms import Add, Adjoint, Conjugate, Const, Equal, Mul, Term, Trace
from arithion.core.types import BOOL, GAUSSIAN_RAT, RAT, BoolType, GaussianRatType, MatrixType, RatType, Type, is_numeric_type
from arithion.domains.gaussian import GaussianRational
from arithion.domains.matrix import Matrix

class TypeCheckError(TypeError):
    pass

def _matches(value: Any, type_: Type) -> bool:
    if isinstance(type_, BoolType):
        return isinstance(value, bool)
    if isinstance(type_, RatType):
        return isinstance(value, Fraction)
    if isinstance(type_, GaussianRatType):
        return isinstance(value, GaussianRational)
    if isinstance(type_, MatrixType):
        if not isinstance(value, Matrix) or value.shape != (type_.rows, type_.cols):
            return False
        return all(_matches(cell, type_.element) for row in value.data for cell in row)
    return False

def infer(term: Term) -> Type:
    if isinstance(term, Const):
        if not _matches(term.value, term.type):
            raise TypeCheckError(f"constant value does not inhabit declared type {term.type!r}")
        return term.type
    if isinstance(term, (Add, Mul)):
        left_type = infer(term.left)
        right_type = infer(term.right)
        if isinstance(term, Add):
            if left_type != right_type:
                raise TypeCheckError(f"addition operand mismatch: {left_type!r} versus {right_type!r}")
            if is_numeric_type(left_type) or isinstance(left_type, MatrixType):
                return left_type
            raise TypeCheckError(f"addition is not defined for type {left_type!r}")
        if is_numeric_type(left_type) and left_type == right_type:
            return left_type
        if isinstance(left_type, MatrixType) and isinstance(right_type, MatrixType):
            if left_type.cols != right_type.rows or left_type.element != right_type.element:
                raise TypeCheckError("matrix multiplication dimensions or scalar domains do not match")
            return MatrixType(left_type.rows, right_type.cols, left_type.element)
        raise TypeCheckError(f"multiplication is not defined for operand types {left_type!r} and {right_type!r}")
    if isinstance(term, Equal):
        left_type = infer(term.left)
        right_type = infer(term.right)
        if left_type != right_type:
            raise TypeCheckError(f"equality operands have different types: {left_type!r} and {right_type!r}")
        return BOOL
    if isinstance(term, Trace):
        matrix_type = infer(term.matrix)
        if not isinstance(matrix_type, MatrixType) or matrix_type.rows != matrix_type.cols:
            raise TypeCheckError("trace requires a square matrix")
        return matrix_type.element
    if isinstance(term, Conjugate):
        value_type = infer(term.value)
        if isinstance(value_type, GaussianRatType):
            return GAUSSIAN_RAT
        if isinstance(value_type, MatrixType) and isinstance(value_type.element, GaussianRatType):
            return value_type
        raise TypeCheckError(f"conjugation is not defined for type {value_type!r}")
    if isinstance(term, Adjoint):
        matrix_type = infer(term.matrix)
        if not isinstance(matrix_type, MatrixType):
            raise TypeCheckError("adjoint requires a matrix")
        return MatrixType(matrix_type.cols, matrix_type.rows, matrix_type.element)
    raise TypeCheckError(f"unknown term node: {type(term).__name__}")
