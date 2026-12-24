"""Finite exact matrices with explicit dimensions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Matrix(Generic[T]):
    data: tuple[tuple[T, ...], ...]

    def __init__(self, rows: tuple[tuple[T, ...], ...] | list[list[T]]) -> None:
        canonical = tuple(tuple(row) for row in rows)
        if not canonical or not canonical[0]:
            raise ValueError("matrices must have at least one row and one column")
        width = len(canonical[0])
        if any(len(row) != width for row in canonical):
            raise ValueError("matrix rows must have equal length")
        object.__setattr__(self, "data", canonical)

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.data), len(self.data[0])

    def __getitem__(self, index: int) -> tuple[T, ...]:
        return self.data[index]

    def __add__(self, other: "Matrix[T]") -> "Matrix[T]":
        if self.shape != other.shape:
            raise ValueError(f"cannot add matrix shapes {self.shape} and {other.shape}")
        return Matrix([
            [self.data[i][j] + other.data[i][j] for j in range(self.shape[1])]
            for i in range(self.shape[0])
        ])

    def __matmul__(self, other: "Matrix[T]") -> "Matrix[T]":
        rows, inner = self.shape
        other_inner, cols = other.shape
        if inner != other_inner:
            raise ValueError(f"cannot multiply matrix shapes {self.shape} and {other.shape}")
        zero = self.data[0][0] * 0
        out: list[list[T]] = []
        for i in range(rows):
            row: list[T] = []
            for j in range(cols):
                total = zero
                for k in range(inner):
                    total = total + self.data[i][k] * other.data[k][j]
                row.append(total)
            out.append(row)
        return Matrix(out)

    def kronecker(self, other: "Matrix[T]") -> "Matrix[T]":
        """Return A ⊗ B in left-major row and column basis order.

        The row pair (i, k) is encoded as i * other.rows + k.
        The column pair (j, l) is encoded as j * other.cols + l.
        Thus (A ⊗ B)[(i,k),(j,l)] = A[i,j] * B[k,l].
        """
        if not isinstance(other, Matrix):
            raise TypeError("Kronecker product requires another Matrix")
        rows, cols = self.shape
        other_rows, other_cols = other.shape
        output: list[list[T]] = []
        for i in range(rows):
            for k in range(other_rows):
                output.append([
                    self.data[i][j] * other.data[k][ell]
                    for j in range(cols)
                    for ell in range(other_cols)
                ])
        return Matrix(output)

    def trace(self) -> T:
        rows, cols = self.shape
        if rows != cols:
            raise ValueError("trace is defined only for square matrices")
        total = self.data[0][0] * 0
        for i in range(rows):
            total = total + self.data[i][i]
        return total

    def conjugate(self) -> "Matrix[T]":
        return Matrix([
            [value.conjugate() if hasattr(value, "conjugate") else value for value in row]
            for row in self.data
        ])

    def conjugate_transpose(self) -> "Matrix[T]":
        rows, cols = self.shape
        return Matrix([
            [
                self.data[i][j].conjugate()
                if hasattr(self.data[i][j], "conjugate")
                else self.data[i][j]
                for i in range(rows)
            ]
            for j in range(cols)
        ])

    @classmethod
    def identity(cls, size: int, one: T) -> "Matrix[T]":
        if isinstance(size, bool) or not isinstance(size, int):
            raise TypeError("identity size must be an integer")
        if size <= 0:
            raise ValueError("identity size must be positive")
        zero = one * 0
        return cls([[one if i == j else zero for j in range(size)] for i in range(size)])

    def determinant_2x2(self) -> T:
        if self.shape != (2, 2):
            raise ValueError("determinant_2x2 requires a 2x2 matrix")
        return self.data[0][0] * self.data[1][1] - self.data[0][1] * self.data[1][0]


@dataclass(frozen=True)
class BlockMatrix(Generic[T]):
    blocks: tuple[tuple[Matrix[T], ...], ...]

    def __init__(
        self,
        blocks: tuple[tuple[Matrix[T], ...], ...] | list[list[Matrix[T]]],
    ) -> None:
        canonical = tuple(tuple(row) for row in blocks)
        if not canonical or not canonical[0]:
            raise ValueError("block matrix must be non-empty")
        width = len(canonical[0])
        if any(len(row) != width for row in canonical):
            raise ValueError("block rows must have equal length")
        block_shape = canonical[0][0].shape
        if any(block.shape != block_shape for row in canonical for block in row):
            raise ValueError("all blocks must have equal dimensions")
        object.__setattr__(self, "blocks", canonical)

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.blocks), len(self.blocks[0])

    @property
    def block_shape(self) -> tuple[int, int]:
        return self.blocks[0][0].shape

    def __matmul__(self, other: "BlockMatrix[T]") -> "BlockMatrix[T]":
        block_rows, inner = self.shape
        other_inner, block_cols = other.shape
        if inner != other_inner:
            raise ValueError("block matrix dimensions do not align")
        if self.block_shape[1] != other.block_shape[0]:
            raise ValueError("inner block dimensions do not align")
        sample = self.blocks[0][0] @ other.blocks[0][0]
        block_zero = Matrix([[entry * 0 for entry in row] for row in sample.data])
        output: list[list[Matrix[T]]] = []
        for i in range(block_rows):
            out_row: list[Matrix[T]] = []
            for j in range(block_cols):
                total = block_zero
                for k in range(inner):
                    total = total + (self.blocks[i][k] @ other.blocks[k][j])
                out_row.append(total)
            output.append(out_row)
        return BlockMatrix(output)

    def flatten(self) -> Matrix[T]:
        block_height, block_width = self.block_shape
        output: list[list[T]] = []
        for block_row in self.blocks:
            for local_row in range(block_height):
                output.append([
                    value for block in block_row for value in block.data[local_row]
                ])
        if len(output) != self.shape[0] * block_height:
            raise AssertionError("internal flattening dimension mismatch")
        if output and len(output[0]) != self.shape[1] * block_width:
            raise AssertionError("internal flattening dimension mismatch")
        return Matrix(output)

    def block_trace(self) -> T:
        if self.shape[0] != self.shape[1]:
            raise ValueError("block trace requires a square block matrix")
        if self.block_shape[0] != self.block_shape[1]:
            raise ValueError("block trace requires square blocks")
        total = self.blocks[0][0].trace() * 0
        for i in range(self.shape[0]):
            total = total + self.blocks[i][i].trace()
        return total
