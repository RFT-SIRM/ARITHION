"""Exact interpreter for well-typed Arithion core terms."""

from __future__ import annotations

from arithion.core.checker import infer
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
from arithion.domains.tensor import TensorLinearMap, TensorSpaceMap, TensorVector


def _conjugate(value):
    if hasattr(value, "conjugate"):
        return value.conjugate()
    raise TypeError(f"value {type(value).__name__} has no conjugation operation")


def _evaluate_unchecked(term: Term):
    if isinstance(term, Const):
        return term.value
    if isinstance(term, Add):
        return _evaluate_unchecked(term.left) + _evaluate_unchecked(term.right)
    if isinstance(term, Mul):
        left = _evaluate_unchecked(term.left)
        right = _evaluate_unchecked(term.right)
        if hasattr(left, "__matmul__") and hasattr(right, "shape"):
            return left @ right
        return left * right
    if isinstance(term, Equal):
        return _evaluate_unchecked(term.left) == _evaluate_unchecked(term.right)
    if isinstance(term, Trace):
        return _evaluate_unchecked(term.matrix).trace()
    if isinstance(term, Conjugate):
        return _conjugate(_evaluate_unchecked(term.value))
    if isinstance(term, Adjoint):
        return _evaluate_unchecked(term.matrix).conjugate_transpose()
    if isinstance(term, VectorIndex):
        vector_value = _evaluate_unchecked(term.vector)
        index_value = _evaluate_unchecked(term.index)
        return vector_value[index_value]
    if isinstance(term, ApplyLinearMap):
        map_value = _evaluate_unchecked(term.linear_map)
        vector_value = _evaluate_unchecked(term.vector)
        return map_value.apply(vector_value)
    if isinstance(term, ComposeLinearMaps):
        outer = _evaluate_unchecked(term.outer)
        inner = _evaluate_unchecked(term.inner)
        return outer.compose(inner)
    if isinstance(term, ScaleVector):
        vector_value = _evaluate_unchecked(term.vector)
        scalar_value = _evaluate_unchecked(term.scalar)
        return vector_value.scale(scalar_value)
    if isinstance(term, TensorProductVectors):
        left = _evaluate_unchecked(term.left)
        right = _evaluate_unchecked(term.right)
        return TensorVector.from_factors(left, right)
    if isinstance(term, TensorProductMaps):
        left = _evaluate_unchecked(term.left)
        right = _evaluate_unchecked(term.right)
        return TensorLinearMap(left, right)
    if isinstance(term, ApplyTensorMap):
        tensor_map = _evaluate_unchecked(term.tensor_map)
        vector_value = _evaluate_unchecked(term.vector)
        return tensor_map.apply(vector_value)
    if isinstance(term, ComposeTensorMaps):
        outer = _evaluate_unchecked(term.outer)
        inner = _evaluate_unchecked(term.inner)
        return outer.compose(inner)
    if isinstance(term, ApplyTensorSpaceMap):
        structural_map = _evaluate_unchecked(term.structural_map)
        vector_value = _evaluate_unchecked(term.vector)
        return structural_map.apply(vector_value)
    if isinstance(term, ComposeTensorSpaceMaps):
        outer = _evaluate_unchecked(term.outer)
        inner = _evaluate_unchecked(term.inner)
        return outer.compose(inner)
    if isinstance(term, ScaleTensorVector):
        vector_value = _evaluate_unchecked(term.vector)
        scalar_value = _evaluate_unchecked(term.scalar)
        return vector_value.scale(scalar_value)
    raise TypeError(f"unknown term node: {type(term).__name__}")


def evaluate(term: Term):
    """Type-check before evaluation; ill-typed terms are never executed."""
    infer(term)
    return _evaluate_unchecked(term)
