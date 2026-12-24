"""Exact Schur complements and finite boundary-response operators."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable

from arithion.domains.gaussian import GaussianRational
from arithion.domains.matrix import Matrix


class SingularMatrixError(ArithmeticError):
    """The eliminated principal block is singular."""


def _require_exact_matrix(matrix: Matrix) -> type:
    if not isinstance(matrix, Matrix) or matrix.shape[0] != matrix.shape[1]:
        raise ValueError("operation requires a square Matrix")
    sample_type = type(matrix.data[0][0])
    if sample_type not in (Fraction, GaussianRational):
        raise TypeError("exact operator algebra currently supports Q and Q(i)")
    if any(type(value) is not sample_type for row in matrix.data for value in row):
        raise TypeError("matrix entries must use one exact scalar field")
    return sample_type


def inverse_exact(matrix: Matrix) -> Matrix:
    """Invert a square Q or Q(i) matrix and check both inverse identities."""
    sample_type = _require_exact_matrix(matrix)
    one = Fraction(1) if sample_type is Fraction else GaussianRational(1)
    zero = matrix.data[0][0] * 0
    size = matrix.shape[0]
    left = [list(row) for row in matrix.data]
    right = [[one if i == j else zero for j in range(size)] for i in range(size)]

    for column in range(size):
        pivot = next(
            (row for row in range(column, size) if left[row][column] != zero),
            None,
        )
        if pivot is None:
            raise SingularMatrixError("eliminated block is singular")
        if pivot != column:
            left[column], left[pivot] = left[pivot], left[column]
            right[column], right[pivot] = right[pivot], right[column]

        pivot_value = left[column][column]
        left[column] = [value / pivot_value for value in left[column]]
        right[column] = [value / pivot_value for value in right[column]]
        for row in range(size):
            if row == column:
                continue
            factor = left[row][column]
            if factor == zero:
                continue
            left[row] = [
                left[row][j] - factor * left[column][j] for j in range(size)
            ]
            right[row] = [
                right[row][j] - factor * right[column][j] for j in range(size)
            ]

    result = Matrix(right)
    identity = Matrix.identity(size, one)
    if matrix @ result != identity or result @ matrix != identity:
        raise ArithmeticError("exact inverse failed its two-sided multiplication check")
    return result


def _submatrix(matrix: Matrix, rows: tuple[int, ...], columns: tuple[int, ...]) -> Matrix:
    if not rows or not columns:
        raise ValueError("dense Matrix cannot represent an empty block")
    return Matrix([[matrix.data[i][j] for j in columns] for i in rows])


def _subtract(left: Matrix, right: Matrix) -> Matrix:
    if left.shape != right.shape:
        raise ValueError("matrix subtraction requires equal shapes")
    return Matrix([
        [left.data[i][j] - right.data[i][j] for j in range(left.shape[1])]
        for i in range(left.shape[0])
    ])


@dataclass(frozen=True)
class SchurComplement:
    eliminated_indices: tuple[int, ...]
    retained_indices: tuple[int, ...]
    matrix: Matrix


def schur_complement(matrix: Matrix, eliminated_indices: Iterable[int]) -> SchurComplement:
    """Compute S = D - C A^(-1) B for the selected eliminated coordinates."""
    _require_exact_matrix(matrix)
    size = matrix.shape[0]
    eliminated = tuple(eliminated_indices)
    if len(set(eliminated)) != len(eliminated):
        raise ValueError("elimination indices must be unique")
    if any(isinstance(i, bool) or not isinstance(i, int) or i < 0 or i >= size
           for i in eliminated):
        raise IndexError("elimination index is outside the matrix")
    eliminated_set = set(eliminated)
    retained = tuple(i for i in range(size) if i not in eliminated_set)
    if not retained:
        raise ValueError("at least one retained boundary index is required")
    if not eliminated:
        return SchurComplement((), retained, matrix)

    a = _submatrix(matrix, eliminated, eliminated)
    b = _submatrix(matrix, eliminated, retained)
    c = _submatrix(matrix, retained, eliminated)
    d = _submatrix(matrix, retained, retained)
    reduced = _subtract(d, c @ inverse_exact(a) @ b)
    return SchurComplement(eliminated, retained, reduced)


@dataclass(frozen=True)
class BoundaryResponse:
    boundary_vertices: tuple[str, ...]
    eliminated_vertices: tuple[str, ...]
    matrix: Matrix
