"""Block operators with explicit, possibly non-uniform partitions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from arithion.domains.matrix import Matrix

T = TypeVar("T")


def _partition(values: tuple[int, ...] | list[int], label: str) -> tuple[int, ...]:
    result = tuple(values)
    if not result:
        raise ValueError(f"{label} must contain at least one block")
    for value in result:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{label} entries must be integers")
        if value <= 0:
            raise ValueError(f"{label} entries must be positive")
    return result


@dataclass(frozen=True)
class BlockOperator(Generic[T]):
    row_sizes: tuple[int, ...]
    column_sizes: tuple[int, ...]
    blocks: tuple[tuple[Matrix[T], ...], ...]

    def __init__(
        self,
        row_sizes: tuple[int, ...] | list[int],
        column_sizes: tuple[int, ...] | list[int],
        blocks: tuple[tuple[Matrix[T], ...], ...] | list[list[Matrix[T]]],
    ) -> None:
        rows = _partition(row_sizes, "row partition")
        columns = _partition(column_sizes, "column partition")
        canonical = tuple(tuple(row) for row in blocks)
        if len(canonical) != len(rows):
            raise ValueError("block-row count does not match the row partition")
        if any(len(row) != len(columns) for row in canonical):
            raise ValueError("block-column count does not match the column partition")
        if any(not isinstance(block, Matrix) for row in canonical for block in row):
            raise TypeError("every block must be a Matrix")
        sample_type = type(canonical[0][0].data[0][0])
        for i, row in enumerate(canonical):
            for j, block in enumerate(row):
                if block.shape != (rows[i], columns[j]):
                    raise ValueError(
                        f"block ({i},{j}) has shape {block.shape}; expected {(rows[i], columns[j])}"
                    )
                if any(type(value) is not sample_type
                       for values in block.data for value in values):
                    raise TypeError("all block coefficients must use one scalar carrier")
        object.__setattr__(self, "row_sizes", rows)
        object.__setattr__(self, "column_sizes", columns)
        object.__setattr__(self, "blocks", canonical)

    @property
    def shape(self) -> tuple[int, int]:
        return sum(self.row_sizes), sum(self.column_sizes)

    def flatten(self) -> Matrix[T]:
        output: list[list[T]] = []
        for block_row in self.blocks:
            for local_row in range(len(block_row[0].data)):
                output.append([
                    value for block in block_row for value in block.data[local_row]
                ])
        return Matrix(output)

    @classmethod
    def from_matrix(
        cls,
        matrix: Matrix[T],
        row_sizes: tuple[int, ...] | list[int],
        column_sizes: tuple[int, ...] | list[int],
    ) -> BlockOperator[T]:
        rows = _partition(row_sizes, "row partition")
        columns = _partition(column_sizes, "column partition")
        if matrix.shape != (sum(rows), sum(columns)):
            raise ValueError("partition totals must match the dense matrix shape")
        row_offsets = [0]
        col_offsets = [0]
        for size in rows:
            row_offsets.append(row_offsets[-1] + size)
        for size in columns:
            col_offsets.append(col_offsets[-1] + size)
        blocks = []
        for i in range(len(rows)):
            block_row = []
            for j in range(len(columns)):
                block_row.append(Matrix([
                    [matrix.data[r][c] for c in range(col_offsets[j], col_offsets[j + 1])]
                    for r in range(row_offsets[i], row_offsets[i + 1])
                ]))
            blocks.append(block_row)
        return cls(rows, columns, blocks)

    def __matmul__(self, other: BlockOperator[T]) -> BlockOperator[T]:
        if not isinstance(other, BlockOperator):
            return NotImplemented
        if self.column_sizes != other.row_sizes:
            raise ValueError("inner block partitions must match exactly")
        dense = self.flatten() @ other.flatten()
        return BlockOperator.from_matrix(dense, self.row_sizes, other.column_sizes)

    def trace(self) -> T:
        if self.row_sizes != self.column_sizes:
            raise ValueError("block trace requires identical row and column partitions")
        return self.flatten().trace()
