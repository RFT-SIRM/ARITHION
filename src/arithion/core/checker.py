"""Static type checker for the initial Arithion expression core."""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from typing import Any

from arithion.core.terms import (
    Add,
    Adjoint,
    ApplyLinearMap,
    ApplyTensorMap,
    ApplyTensorSpaceMap,
    ComposeLinearMaps,
    ComposeTensorMaps,
    ComposeTensorSpaceMaps,
    Conjugate,
    Const,
    Div,
    Equal,
    Let,
    Lambda,
    ApplyFunction,
    free_variables,
    Mul,
    PowInt,
    ScaleTensorVector,
    ScaleVector,
    Term,
    TensorProductMaps,
    TensorProductVectors,
    Trace,
    VectorIndex,
    Var,
)
from arithion.core.types import (
    BOOL,
    GAUSSIAN_RAT,
    FunctionType,
    BoolType,
    FiniteIndexType,
    GaussianRatType,
    LinearMapType,
    MatrixType,
    RatType,
    TensorLinearMapType,
    TensorVectorType,
    TensorSpaceMapType,
    TensorUnitType,
    TensorSpaceType,
    Type,
    VectorType,
    is_numeric_type,
)
from arithion.core.names import validate_identifier
from arithion.core.environment import Closure
from arithion.domains.gaussian import GaussianRational
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.tensor import (
    TensorLinearMap, TensorShape, TensorSpaceMap, TensorUnitShape,
    TensorUnitValue, TensorVector, UNIT_SHAPE,
)
from arithion.domains.vector import FiniteIndex, Vector


class TypeCheckError(TypeError):
    pass


def _shape_from_type(type_: TensorSpaceType) -> int | TensorShape | TensorUnitShape:
    if isinstance(type_, TensorUnitType):
        return UNIT_SHAPE
    if isinstance(type_, VectorType):
        return type_.size
    if isinstance(type_, TensorVectorType):
        return TensorShape(
            _shape_from_type(type_.left),
            _shape_from_type(type_.right),
        )
    raise TypeCheckError(f"unsupported tensor factor type {type_!r}")


def _compose_map_types(
    outer: LinearMapType | TensorLinearMapType,
    inner: LinearMapType | TensorLinearMapType,
) -> LinearMapType | TensorLinearMapType:
    if isinstance(outer, LinearMapType) and isinstance(inner, LinearMapType):
        if inner.codomain != outer.domain:
            raise TypeCheckError("linear-map factor composition endpoints do not match")
        return LinearMapType(inner.domain, outer.codomain)
    if isinstance(outer, TensorLinearMapType) and isinstance(inner, TensorLinearMapType):
        if inner.codomain != outer.domain:
            raise TypeCheckError("tensor-map factor composition endpoints do not match")
        return TensorLinearMapType(
            _compose_map_types(outer.left, inner.left),
            _compose_map_types(outer.right, inner.right),
        )
    raise TypeCheckError("tensor-map composition must preserve each factor-tree node")


def _matches(value: Any, type_: Type) -> bool:
    if isinstance(type_, FunctionType):
        if not isinstance(value, Closure) or value.function_type != type_:
            return False
        captured = dict(value.captured)
        expected_names = free_variables(value.body) - {value.parameter}
        if set(captured) != expected_names:
            return False
        if any(not _matches(binding.value, binding.type) for binding in captured.values()):
            return False
        context = {name: binding.type for name, binding in value.captured}
        context[value.parameter] = value.parameter_type
        try:
            return _infer(value.body, context) == value.function_type.codomain
        except TypeCheckError:
            return False
    if isinstance(type_, TensorUnitType):
        if not isinstance(value, TensorUnitValue):
            return False
        if isinstance(type_.element, RatType):
            return isinstance(value.value, Fraction)
        if isinstance(type_.element, GaussianRatType):
            return isinstance(value.value, GaussianRational)
        return False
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
        expected_shape = TensorShape(
            _shape_from_type(type_.left),
            _shape_from_type(type_.right),
        )
        return (
            isinstance(value, TensorVector)
            and value.shape == expected_shape
            and all(_matches(entry, type_.element) for entry in value.entries)
        )
    if isinstance(type_, TensorSpaceMapType):
        return (
            isinstance(value, TensorSpaceMap)
            and value.domain_shape == _shape_from_type(type_.domain)
            and value.codomain_shape == _shape_from_type(type_.codomain)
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


def infer(term: Term, context: Mapping[str, Type] | None = None) -> Type:
    """Infer a term's type in an explicit lexical typing context."""
    if context is None:
        bindings: dict[str, Type] = {}
    elif not isinstance(context, Mapping):
        raise TypeError("typing context must be a mapping from names to types")
    else:
        bindings = {}
        for name, type_ in context.items():
            try:
                validate_identifier(name)
            except ValueError as exc:
                raise TypeCheckError(f"invalid typing-context identifier: {name!r}") from exc
            if not isinstance(type_, Type):
                raise TypeCheckError(f"type context entry {name!r} is not an Arithion Type")
            bindings[name] = type_
    return _infer(term, bindings)


def _infer(term: Term, context: Mapping[str, Type]) -> Type:
    if isinstance(term, Var):
        try:
            return context[term.name]
        except KeyError:
            raise TypeCheckError(f"unbound variable {term.name!r}") from None
    if isinstance(term, Let):
        value_type = _infer(term.value, context)
        inner_context = dict(context)
        inner_context[term.name] = value_type
        return _infer(term.body, inner_context)

    if isinstance(term, Lambda):
        inner_context = dict(context)
        inner_context[term.parameter] = term.parameter_type
        body_type = _infer(term.body, inner_context)
        return FunctionType(term.parameter_type, body_type)

    if isinstance(term, ApplyFunction):
        function_type = _infer(term.function, context)
        if not isinstance(function_type, FunctionType):
            raise TypeCheckError("function application requires a function-typed expression")
        argument_type = _infer(term.argument, context)
        if argument_type != function_type.domain:
            raise TypeCheckError(
                f"function argument type {argument_type!r} does not match domain {function_type.domain!r}"
            )
        return function_type.codomain

    if isinstance(term, Const):
        if not _matches(term.value, term.type):
            raise TypeCheckError(
                f"constant value does not inhabit declared type {term.type!r}"
            )
        return term.type

    if isinstance(term, (Add, Mul, Div)):
        left_type = _infer(term.left, context)
        right_type = _infer(term.right, context)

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

        if isinstance(term, Div):
            if is_numeric_type(left_type) and left_type == right_type:
                return left_type
            raise TypeCheckError(
                "division requires two operands from the same exact scalar field Q or Q(i)"
            )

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

    if isinstance(term, PowInt):
        base_type = _infer(term.base, context)
        if not is_numeric_type(base_type):
            raise TypeCheckError(
                "integer powers are defined only for exact scalar fields Q and Q(i)"
            )
        return base_type

    if isinstance(term, Equal):
        left_type = _infer(term.left, context)
        right_type = _infer(term.right, context)
        if left_type != right_type:
            raise TypeCheckError(
                f"equality operands have different types: {left_type!r} and {right_type!r}"
            )
        if isinstance(left_type, FunctionType):
            raise TypeCheckError("function extensional equality is not defined")
        return BOOL

    if isinstance(term, Trace):
        matrix_type = _infer(term.matrix, context)
        if not isinstance(matrix_type, MatrixType) or matrix_type.rows != matrix_type.cols:
            raise TypeCheckError("trace requires a square matrix")
        return matrix_type.element

    if isinstance(term, Conjugate):
        value_type = _infer(term.value, context)
        if isinstance(value_type, GaussianRatType):
            return GAUSSIAN_RAT
        if isinstance(value_type, MatrixType) and isinstance(value_type.element, GaussianRatType):
            return value_type
        raise TypeCheckError(f"conjugation is not defined for type {value_type!r}")

    if isinstance(term, Adjoint):
        matrix_type = _infer(term.matrix, context)
        if not isinstance(matrix_type, MatrixType):
            raise TypeCheckError("adjoint requires a matrix")
        return MatrixType(matrix_type.cols, matrix_type.rows, matrix_type.element)

    if isinstance(term, VectorIndex):
        vector_type = _infer(term.vector, context)
        index_type = _infer(term.index, context)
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
        map_type = _infer(term.linear_map, context)
        vector_type = _infer(term.vector, context)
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
        outer_type = _infer(term.outer, context)
        inner_type = _infer(term.inner, context)
        if not isinstance(outer_type, LinearMapType) or not isinstance(inner_type, LinearMapType):
            raise TypeCheckError("composition requires two linear maps")
        if inner_type.codomain != outer_type.domain:
            raise TypeCheckError(
                "linear-map composition mismatch: inner codomain "
                f"{inner_type.codomain!r} does not match outer domain {outer_type.domain!r}"
            )
        return LinearMapType(inner_type.domain, outer_type.codomain)

    if isinstance(term, ScaleVector):
        vector_type = _infer(term.vector, context)
        scalar_type = _infer(term.scalar, context)
        if not isinstance(vector_type, VectorType):
            raise TypeCheckError("scalar multiplication requires a vector")
        if scalar_type != vector_type.element:
            raise TypeCheckError(
                f"vector scalar domain {vector_type.element!r} does not match scalar {scalar_type!r}"
            )
        return vector_type

    if isinstance(term, TensorProductVectors):
        left_type = _infer(term.left, context)
        right_type = _infer(term.right, context)
        valid_vector_types = (VectorType, TensorVectorType, TensorUnitType)
        if not isinstance(left_type, valid_vector_types) or not isinstance(right_type, valid_vector_types):
            raise TypeCheckError("tensor product of vectors requires two vector operands")
        if left_type.element != right_type.element:
            raise TypeCheckError("tensor-vector factors must use the same scalar field")
        return TensorVectorType(left_type, right_type)

    if isinstance(term, TensorProductMaps):
        left_type = _infer(term.left, context)
        right_type = _infer(term.right, context)
        valid_map_types = (LinearMapType, TensorLinearMapType)
        if not isinstance(left_type, valid_map_types) or not isinstance(right_type, valid_map_types):
            raise TypeCheckError("tensor product of maps requires two linear-map operands")
        if left_type.element != right_type.element:
            raise TypeCheckError("tensor-map factors must use the same scalar field")
        return TensorLinearMapType(left_type, right_type)

    if isinstance(term, ApplyTensorMap):
        map_type = _infer(term.tensor_map, context)
        vector_type = _infer(term.vector, context)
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
        outer_type = _infer(term.outer, context)
        inner_type = _infer(term.inner, context)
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
            _compose_map_types(outer_type.left, inner_type.left),
            _compose_map_types(outer_type.right, inner_type.right),
        )

    if isinstance(term, ApplyTensorSpaceMap):
        structural_type = _infer(term.structural_map, context)
        vector_type = _infer(term.vector, context)
        if not isinstance(structural_type, TensorSpaceMapType):
            raise TypeCheckError("structural tensor-map application requires a structural map")
        if not isinstance(vector_type, TensorVectorType):
            raise TypeCheckError("structural tensor-map application requires a tensor vector")
        if structural_type.domain != vector_type:
            raise TypeCheckError("structural tensor-map domain does not match tensor-vector type")
        return structural_type.codomain

    if isinstance(term, ComposeTensorSpaceMaps):
        outer_type = _infer(term.outer, context)
        inner_type = _infer(term.inner, context)
        if not isinstance(outer_type, TensorSpaceMapType) or not isinstance(
            inner_type, TensorSpaceMapType
        ):
            raise TypeCheckError("structural-map composition requires two structural tensor maps")
        if inner_type.codomain != outer_type.domain:
            raise TypeCheckError("structural tensor-map composition endpoints do not match")
        return TensorSpaceMapType(inner_type.domain, outer_type.codomain)

    if isinstance(term, ScaleTensorVector):
        vector_type = _infer(term.vector, context)
        scalar_type = _infer(term.scalar, context)
        if not isinstance(vector_type, TensorVectorType):
            raise TypeCheckError("tensor scalar multiplication requires a tensor vector")
        if scalar_type != vector_type.element:
            raise TypeCheckError(
                f"tensor-vector scalar domain {vector_type.element!r} does not match scalar {scalar_type!r}"
            )
        return vector_type

    raise TypeCheckError(f"unknown term node: {type(term).__name__}")
