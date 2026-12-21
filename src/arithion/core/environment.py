"""Typed runtime bindings for open core terms."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from arithion.core.types import Type
@dataclass(frozen=True)
class Binding:
    """A runtime value paired with its declared Arithion type."""
    type: Type
    value: Any
    def __post_init__(self) -> None:
        if not isinstance(self.type, Type):
            raise TypeError("runtime binding type must be an Arithion Type")
