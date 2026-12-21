"""Static type checker for the initial Arithion expression core."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from arithion.core.terms import (
    Add,
    Adjoint,
    ApplyLinearMap,
    ApplyTensorMap,
    ComposeLinearMaps,
    ComposeTensorMaps,
    Conjugate,
    Const,
    Equal,
    Mul,
    ScaleTensorVector,
    ScaleVector,
    Term,
    TensorProductMaps,
    TensorProductVectors,
    Trace,
    VectorIndex,
)
from arithion.core.types import (
    BOOL,
    GAUSSIAN_RAT,
    BoolType,
    FiniteIndexType,
    GaussianRatType,
    LinearMapType,
    MatrixType,
    RatType,
    TensorLinearMapType,
    TensorVectorType,
    Type,
    VectorType,
    is_numeric_type,
)
from arithion.domains.gaussian import GaussianRational
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import TensorLinearMap, TensorVector
from arithion.domains.vector import FiniteIndex, Vector


class TypeCheckError(TypeError):
    pass


def _matches(value: Any, type_: Type) -> bool:
    if isinstance(type_, BoolType):
        return isinstance(value, bool)
    if isinstance(type_, RatType):
        return isinstance(value, Fraction)
    if isinstance(type_, GaussianRatType):
        return isinstance(value, GaussianRational)
    if isinstance(type_, FiniteIndexType):
        return isinstance(value, FiniteIndex) and value.size == type_.size
    if isinstance(type_, VectorType):
        return (
            isinstance(value, Vector)
            and value.dimension == type_.size
            and all(_matches(entry, type_.element) for entry in value.entries)
        )
    if isinstance(type_, TensorVectorType):
        return (
            isinstance(value, TensorVector)
            and value.left_dimension == type_.left.size
            and value.right_dimension == type_.right.size
            and all(_matches(entry, type_.element) for entry in value.entries)
        )
    if isinstance(type_, MatrixType):
        if not isinstance(value, Matrix) or value.shape != (type_.rows, type_.cols):
            return False
        return all(
            _matches(cell, type_.element)
            for row in value.data for cell in row
        )
    if isinstance(type_, LinearMapType):
        if not isinstance(value, LinearMap):
            return False
        expected_shape = (type_.codomain.size, type_.domain.size)
        if value.matrix.shape != expected_shape:
            return False
        return all(
            _matches(cell, type_.domain.element)
            for row in value.matrix.data for cell in row
        )
    if isinstance(type_, TensorLinearMapType):
        return (
            isinstance(value, TensorLinearMap)
            and _matches(value.left, type_.left)
            and _matches(value.right, type_.right)
        )
    return False


def infer(term: Term) -> Type:
    if isinstance(term, Const):
        if not _matches(term.value, term.type):
            raise TypeCheckError(
                f"constant value does not inhabit declared type {term.type!r}"
            )
        return term.type

    if isinstance(term, (Add, Mul)):
        left_type = infer(term.left)
        right_type = infer(term.right)

        if isinstance(term, Add):
            if left_type != right_type:
                raise TypeCheckError(
                    f"addition operand mismatch: {left_type!r} versus {right_type!r}"
                )
            if is_numeric_type(left_type) or isinstance(
                left_type, (MatrixType, VectorType, TensorVectorType)
            ):
                return left_type
            raise TypeCheckError(f"addition is not defined for type {left_type!r}")

        if is_numeric_type(left_type) and left_type == right_type:
            return left_type
        if isinstance(left_type, MatrixType) and isinstance(right_type, MatrixType):
            if left_type.cols != right_type.rows or left_type.element != right_type.element:
                raise TypeCheckError(
                    "matrix multiplication dimensions or scalar domains do not match"
                )
            return MatrixType(left_type.rows, right_type.cols, left_type.element)
        raise TypeCheckError(
            f"multiplication is not defined for operand types {left_type!r} and {right_type!r}"
        )

    if isinstance(term, Equal):
        left_type = infer(term.left)
        right_type = infer(term.right)
        if left_type != right_type:
            raise TypeCheckError(
                f"equality operands have different types: {left_type!r} and {right_type!r}"
            )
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

    if isinstance(term, VectorIndex):
        vector_type = infer(term.vector)
        index_type = infer(term.index)
        if not isinstance(vector_type, VectorType):
            raise TypeCheckError("vector indexing requires a vector")
        if not isinstance(index_type, FiniteIndexType):
            raise TypeCheckError("vector index must have a finite index type Fin(n)")
        if index_type.size != vector_type.size:
            raise TypeCheckError(
                f"index type Fin({index_type.size}) does not match vector dimension {vector_type.size}"
            )
        return vector_type.element

    if isinstance(term, ApplyLinearMap):
        map_type = infer(term.linear_map)
        vector_type = infer(term.vector)
        if not isinstance(map_type, LinearMapType):
            raise TypeCheckError("application requires a linear map")
        if not isinstance(vector_type, VectorType):
            raise TypeCheckError("linear map application requires a vector argument")
        if map_type.domain != vector_type:
            raise TypeCheckError(
                f"linear map domain {map_type.domain!r} does not match argument type {vector_type!r}"
            )
        return map_type.codomain

    if isinstance(term, ComposeLinearMaps):
        outer_type = infer(term.outer)
        inner_type = infer(term.inner)
        if not isinstance(outer_type, LinearMapType) or not isinstance(inner_type, LinearMapType):
            raise TypeCheckError("composition requires two linear maps")
        if inner_type.codomain != outer_type.domain:
            raise TypeCheckError(
                "linear-map composition mismatch: inner codomain "
                f"{inner_type.codomain!r} does not match outer domain {outer_type.domain!r}"
            )
        return LinearMapType(inner_type.domain, outer_type.codomain)

    if isinstance(term, ScaleVector):
        vector_type = infer(term.vector)
        scalar_type = infer(term.scalar)
        if not isinstance(vector_type, VectorType):
            raise TypeCheckError("scalar multiplication requires a vector")
        if scalar_type != vector_type.element:
            raise TypeCheckError(
                f"vector scalar domain {vector_type.element!r} does not match scalar {scalar_type!r}"
            )
        return vector_type

    if isinstance(term, TensorProductVectors):
        left_type = infer(term.left)
        right_type = infer(term.right)
        if not isinstance(left_type, VectorType) or not isinstance(right_type, VectorType):
            raise TypeCheckError("tensor product of vectors requires two vector operands")
        if left_type.element != right_type.element:
            raise TypeCheckError("tensor-vector factors must use the same scalar field")
        return TensorVectorType(left_type, right_type)

    if isinstance(term, TensorProductMaps):
        left_type = infer(term.left)
        right_type = infer(term.right)
        if not isinstance(left_type, LinearMapType) or not isinstance(right_type, LinearMapType):
            raise TypeCheckError("tensor product of maps requires two linear-map operands")
        if left_type.domain.element != right_type.domain.element:
            raise TypeCheckError("tensor-map factors must use the same scalar field")
        return TensorLinearMapType(left_type, right_type)

    if isinstance(term, ApplyTensorMap):
        map_type = infer(term.tensor_map)
        vector_type = infer(term.vector)
        if not isinstance(map_type, TensorLinearMapType):
            raise TypeCheckError("tensor-map application requires a tensor linear map")
        if not isinstance(vector_type, TensorVectorType):
            raise TypeCheckError("tensor-map application requires a tensor vector")
        if map_type.domain != vector_type:
            raise TypeCheckError(
                f"tensor-map domain {map_type.domain!r} does not match argument type {vector_type!r}"
            )
        return map_type.codomain

    if isinstance(term, ComposeTensorMaps):
        outer_type = infer(term.outer)
        inner_type = infer(term.inner)
        if not isinstance(outer_type, TensorLinearMapType) or not isinstance(
            inner_type, TensorLinearMapType
        ):
            raise TypeCheckError("tensor-map composition requires two tensor linear maps")
        if inner_type.codomain != outer_type.domain:
            raise TypeCheckError(
                "tensor-map composition mismatch: inner codomain "
                f"{inner_type.codomain!r} does not match outer domain {outer_type.domain!r}"
            )
        return TensorLinearMapType(
            LinearMapType(inner_type.left.domain, outer_type.left.codomain),
            LinearMapType(inner_type.right.domain, outer_type.right.codomain),
        )

    if isinstance(term, ScaleTensorVector):
        vector_type = infer(term.vector)
        scalar_type = infer(term.scalar)
        if not isinstance(vector_type, TensorVectorType):
            raise TypeCheckError("tensor scalar multiplication requires a tensor vector")
        if scalar_type != vector_type.element:
            raise TypeCheckError(
                f"tensor-vector scalar domain {vector_type.element!r} does not match scalar {scalar_type!r}"
            )
        return vector_type

    raise TypeCheckError(f"unknown term node: {type(term).__name__}")
