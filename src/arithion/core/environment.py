"""Typed runtime bindings for open core terms."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from arithion.core.types import FunctionType, Type
from arithion.core.names import validate_identifier
from arithion.core.terms import Term
@dataclass(frozen=True)
class Binding:
    """A runtime value paired with its declared Arithion type."""
    type: Type
    value: Any
    def __post_init__(self) -> None:
        if not isinstance(self.type, Type):
            raise TypeError("runtime binding type must be an Arithion Type")


@dataclass(frozen=True)
class Closure:
    """An immutable lexical closure with a sorted typed environment snapshot."""

    parameter: str
    parameter_type: Type
    body: Any
    function_type: FunctionType
    captured: tuple[tuple[str, Binding], ...]

    def __post_init__(self) -> None:
        validate_identifier(self.parameter)
        if not isinstance(self.parameter_type, Type):
            raise TypeError("closure parameter type must be an Arithion Type")
        if not isinstance(self.body, Term):
            raise TypeError("closure body must be an Arithion term")
        if not isinstance(self.function_type, FunctionType):
            raise TypeError("closure function_type must be a FunctionType")
        if self.function_type.domain != self.parameter_type:
            raise ValueError("closure parameter type does not match its function type")
        if type(self.captured) is not tuple:
            raise TypeError("closure captures must be an immutable tuple")
        names = tuple(name for name, _ in self.captured)
        if names != tuple(sorted(set(names))):
            raise ValueError("closure captures must have unique sorted names")
        if self.parameter in names:
            raise ValueError("closure must not capture its own parameter")
        for name, binding in self.captured:
            validate_identifier(name)
            if not isinstance(binding, Binding):
                raise TypeError("closure captures must contain typed Binding values")
