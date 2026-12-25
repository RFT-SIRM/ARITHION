"""Exact interpreter for well-typed Arithion core terms."""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction

from arithion.core.checker import TypeCheckError, infer
from arithion.core.environment import Binding, Closure
from arithion.core.names import validate_identifier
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
from arithion.domains.gaussian import GaussianRational
from arithion.domains.tensor import TensorLinearMap, TensorSpaceMap, TensorVector


class EvaluationError(TypeError):
    """Raised when a typed term violates a runtime evaluation contract."""


def _conjugate(value):
    if hasattr(value, "conjugate"):
        return value.conjugate()
    raise TypeError(f"value {type(value).__name__} has no conjugation operation")


def _power_exact_scalar(value, exponent: int):
    """Evaluate a bounded integer power without converting to floating point."""
    if type(value) is Fraction:
        zero, one = Fraction(0), Fraction(1)
    elif type(value) is GaussianRational:
        zero, one = GaussianRational(0), GaussianRational(1)
    else:
        raise EvaluationError(
            f"integer power does not support scalar {type(value).__name__}"
        )

    if exponent == 0:
        if value == zero:
            raise EvaluationError("0^0 is undefined in the Arithion exact core")
        return one

    if exponent < 0:
        if value == zero:
            raise ZeroDivisionError("zero cannot be raised to a negative integer power")
        value = one / value
        exponent = -exponent

    result = one
    while exponent:
        if exponent & 1:
            result = result * value
        exponent >>= 1
        if exponent:
            value = value * value
    return result


def _evaluate_unchecked(term: Term, environment: Mapping[str, Binding]):
    if isinstance(term, Var):
        return environment[term.name].value
    if isinstance(term, Let):
        outer_types = {name: binding.type for name, binding in environment.items()}
        value_type = infer(term.value, outer_types)
        value = _evaluate_unchecked(term.value, environment)
        inner_environment = dict(environment)
        inner_environment[term.name] = Binding(value_type, value)
        return _evaluate_unchecked(term.body, inner_environment)
    if isinstance(term, Lambda):
        outer_types = {name: binding.type for name, binding in environment.items()}
        function_type = infer(term, outer_types)
        captured_names = free_variables(term.body) - {term.parameter}
        missing = captured_names - environment.keys()
        if missing:
            raise EvaluationError(f"missing closure captures: {sorted(missing)}")
        captured = tuple((name, environment[name]) for name in sorted(captured_names))
        return Closure(term.parameter, term.parameter_type, term.body, function_type, captured)
    if isinstance(term, ApplyFunction):
        function_value = _evaluate_unchecked(term.function, environment)
        if not isinstance(function_value, Closure):
            raise EvaluationError("function application expected a closure value")
        argument_value = _evaluate_unchecked(term.argument, environment)
        try:
            infer(Const(argument_value, function_value.parameter_type))
        except TypeCheckError as exc:
            raise EvaluationError(
                "runtime function argument does not inhabit its parameter type"
            ) from exc
        call_environment = dict(function_value.captured)
        call_environment[function_value.parameter] = Binding(
            function_value.parameter_type, argument_value
        )
        return _evaluate_unchecked(function_value.body, call_environment)
    if isinstance(term, Const):
        return term.value
    if isinstance(term, Add):
        return _evaluate_unchecked(term.left, environment) + _evaluate_unchecked(term.right, environment)
    if isinstance(term, Div):
        return _evaluate_unchecked(term.left, environment) / _evaluate_unchecked(term.right, environment)
    if isinstance(term, PowInt):
        return _power_exact_scalar(
            _evaluate_unchecked(term.base, environment),
            term.exponent,
        )
    if isinstance(term, Mul):
        left = _evaluate_unchecked(term.left, environment)
        right = _evaluate_unchecked(term.right, environment)
        if hasattr(left, "__matmul__") and hasattr(right, "shape"):
            return left @ right
        return left * right
    if isinstance(term, Equal):
        return _evaluate_unchecked(term.left, environment) == _evaluate_unchecked(term.right, environment)
    if isinstance(term, Trace):
        return _evaluate_unchecked(term.matrix, environment).trace()
    if isinstance(term, Conjugate):
        return _conjugate(_evaluate_unchecked(term.value, environment))
    if isinstance(term, Adjoint):
        return _evaluate_unchecked(term.matrix, environment).conjugate_transpose()
    if isinstance(term, VectorIndex):
        vector_value = _evaluate_unchecked(term.vector, environment)
        index_value = _evaluate_unchecked(term.index, environment)
        return vector_value[index_value]
    if isinstance(term, ApplyLinearMap):
        map_value = _evaluate_unchecked(term.linear_map, environment)
        vector_value = _evaluate_unchecked(term.vector, environment)
        return map_value.apply(vector_value)
    if isinstance(term, ComposeLinearMaps):
        outer = _evaluate_unchecked(term.outer, environment)
        inner = _evaluate_unchecked(term.inner, environment)
        return outer.compose(inner)
    if isinstance(term, ScaleVector):
        vector_value = _evaluate_unchecked(term.vector, environment)
        scalar_value = _evaluate_unchecked(term.scalar, environment)
        return vector_value.scale(scalar_value)
    if isinstance(term, TensorProductVectors):
        left = _evaluate_unchecked(term.left, environment)
        right = _evaluate_unchecked(term.right, environment)
        return TensorVector.from_factors(left, right)
    if isinstance(term, TensorProductMaps):
        left = _evaluate_unchecked(term.left, environment)
        right = _evaluate_unchecked(term.right, environment)
        return TensorLinearMap(left, right)
    if isinstance(term, ApplyTensorMap):
        tensor_map = _evaluate_unchecked(term.tensor_map, environment)
        vector_value = _evaluate_unchecked(term.vector, environment)
        return tensor_map.apply(vector_value)
    if isinstance(term, ComposeTensorMaps):
        outer = _evaluate_unchecked(term.outer, environment)
        inner = _evaluate_unchecked(term.inner, environment)
        return outer.compose(inner)
    if isinstance(term, ApplyTensorSpaceMap):
        structural_map = _evaluate_unchecked(term.structural_map, environment)
        vector_value = _evaluate_unchecked(term.vector, environment)
        return structural_map.apply(vector_value)
    if isinstance(term, ComposeTensorSpaceMaps):
        outer = _evaluate_unchecked(term.outer, environment)
        inner = _evaluate_unchecked(term.inner, environment)
        return outer.compose(inner)
    if isinstance(term, ScaleTensorVector):
        vector_value = _evaluate_unchecked(term.vector, environment)
        scalar_value = _evaluate_unchecked(term.scalar, environment)
        return vector_value.scale(scalar_value)
    raise TypeError(f"unknown term node: {type(term).__name__}")


def evaluate(term: Term, environment: Mapping[str, Binding] | None = None):
    """Type-check under a typed runtime environment before evaluation."""
    if environment is None:
        bindings: dict[str, Binding] = {}
    elif not isinstance(environment, Mapping):
        raise TypeError("runtime environment must be a mapping from names to Binding values")
    else:
        bindings = {}
        for name, binding in environment.items():
            try:
                validate_identifier(name)
            except ValueError as exc:
                raise TypeCheckError(f"invalid runtime binding identifier: {name!r}") from exc
            if not isinstance(binding, Binding):
                raise TypeError(f"runtime binding {name!r} must be a Binding")
            infer(Const(binding.value, binding.type))
            bindings[name] = binding
    context = {name: binding.type for name, binding in bindings.items()}
    infer(term, context)
    return _evaluate_unchecked(term, bindings)
