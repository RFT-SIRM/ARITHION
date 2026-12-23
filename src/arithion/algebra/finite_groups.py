"""Exhaustively checked finite groups and canonical finite examples."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import permutations
from typing import Callable, Generic, TypeVar

E = TypeVar("E")


@dataclass(frozen=True)
class FiniteGroup(Generic[E]):
    """A finite group whose full multiplication table is checked at construction."""

    elements: tuple[E, ...]
    identity: E
    operation: Callable[[E, E], E] = field(compare=False, repr=False)
    _table: tuple[tuple[int, ...], ...] = field(init=False, compare=False, repr=False)
    _index: dict[E, int] = field(init=False, compare=False, repr=False)

    def __init__(
        self,
        elements: tuple[E, ...] | list[E],
        identity: E,
        operation: Callable[[E, E], E],
    ) -> None:
        values = tuple(elements)
        if not values:
            raise ValueError("a finite group must contain at least one element")
        if not callable(operation):
            raise TypeError("group operation must be callable")
        try:
            index = {element: position for position, element in enumerate(values)}
        except TypeError as exc:
            raise TypeError("finite-group elements must be hashable") from exc
        if len(index) != len(values):
            raise ValueError("finite-group elements must be unique")
        if identity not in index:
            raise ValueError("identity must belong to the finite group")

        table_rows: list[tuple[int, ...]] = []
        for left in values:
            row = []
            for right in values:
                product = operation(left, right)
                try:
                    if product not in index:
                        raise ValueError("finite-group operation is not closed")
                except TypeError as exc:
                    raise TypeError("group operation must return hashable carrier elements") from exc
                row.append(index[product])
            table_rows.append(tuple(row))
        table = tuple(table_rows)
        identity_index = index[identity]
        for i in range(len(values)):
            if table[identity_index][i] != i or table[i][identity_index] != i:
                raise ValueError("supplied element does not act as a two-sided identity")
        for i in range(len(values)):
            for j in range(len(values)):
                for k in range(len(values)):
                    if table[table[i][j]][k] != table[i][table[j][k]]:
                        raise ValueError("finite-group operation is not associative")
        for i in range(len(values)):
            if not any(
                table[i][j] == identity_index and table[j][i] == identity_index
                for j in range(len(values))
            ):
                raise ValueError(f"element {values[i]!r} has no two-sided inverse")

        object.__setattr__(self, "elements", values)
        object.__setattr__(self, "identity", identity)
        object.__setattr__(self, "operation", operation)
        object.__setattr__(self, "_table", table)
        object.__setattr__(self, "_index", index)

    def multiply(self, left: E, right: E) -> E:
        try:
            i, j = self._index[left], self._index[right]
        except (KeyError, TypeError) as exc:
            raise KeyError("both operands must belong to the finite group") from exc
        return self.elements[self._table[i][j]]

    def inverse(self, value: E) -> E:
        try:
            i = self._index[value]
        except (KeyError, TypeError) as exc:
            raise KeyError("element must belong to the finite group") from exc
        identity_index = self._index[self.identity]
        for j in range(len(self.elements)):
            if self._table[i][j] == identity_index and self._table[j][i] == identity_index:
                return self.elements[j]
        raise AssertionError("validated group has an inverse for every element")

    @property
    def is_abelian(self) -> bool:
        return all(
            self._table[i][j] == self._table[j][i]
            for i in range(len(self.elements))
            for j in range(len(self.elements))
        )

    def generated_subgroup(self, generators: tuple[E, ...] | list[E]) -> tuple[E, ...]:
        for generator in generators:
            if generator not in self._index:
                raise KeyError("every subgroup generator must belong to the group")
        reached = {self.identity}
        frontier = [self.identity]
        while frontier:
            current = frontier.pop()
            for generator in generators:
                for candidate in (
                    self.multiply(current, generator),
                    self.multiply(generator, current),
                    self.inverse(generator),
                ):
                    if candidate not in reached:
                        reached.add(candidate)
                        frontier.append(candidate)
        return tuple(element for element in self.elements if element in reached)


def cyclic_group(order: int) -> FiniteGroup[int]:
    if isinstance(order, bool) or not isinstance(order, int):
        raise TypeError("cyclic group order must be an integer")
    if order <= 0:
        raise ValueError("cyclic group order must be positive")
    return FiniteGroup(tuple(range(order)), 0, lambda a, b: (a + b) % order)


def compose_permutations(left: tuple[int, ...], right: tuple[int, ...]) -> tuple[int, ...]:
    """Return left after right, (left o right)(i)."""
    if len(left) != len(right):
        raise ValueError("permutations must have equal degree")
    return tuple(left[right[index]] for index in range(len(left)))


def symmetric_group(degree: int) -> FiniteGroup[tuple[int, ...]]:
    if isinstance(degree, bool) or not isinstance(degree, int):
        raise TypeError("permutation degree must be an integer")
    if degree <= 0:
        raise ValueError("permutation degree must be positive")
    values = tuple(permutations(range(degree)))
    return FiniteGroup(values, tuple(range(degree)), compose_permutations)
