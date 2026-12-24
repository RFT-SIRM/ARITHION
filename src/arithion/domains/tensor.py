"""Finite tensor products, recursive factor trees, and structural isomorphisms."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Generic, TypeVar

from arithion.domains.gaussian import GaussianRational
from arithion.domains.linear import LinearMap
from arithion.domains.matrix import Matrix
from arithion.domains.vector import Vector

T = TypeVar("T")

def _positive_dimension(value: int, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{label} must be an integer")
    if value <= 0:
        raise ValueError(f"{label} must be positive")


@dataclass(frozen=True)
class TensorUnitShape:
    """The distinguished one-dimensional tensor-unit leaf."""

    @property
    def dimension(self) -> int:
        return 1


UNIT_SHAPE = TensorUnitShape()


@dataclass(frozen=True)
class TensorShape:
    """A binary tensor-factor tree; integer leaves denote ordinary vector spaces."""

    left: int | TensorShape | TensorUnitShape
    right: int | TensorShape | TensorUnitShape

    def __post_init__(self) -> None:
        _validate_factor_shape(self.left, "left tensor factor")
        _validate_factor_shape(self.right, "right tensor factor")

    @property
    def dimension(self) -> int:
        return factor_dimension(self.left) * factor_dimension(self.right)


def _validate_factor_shape(shape: int | TensorShape | TensorUnitShape, label: str) -> None:
    if isinstance(shape, (TensorShape, TensorUnitShape)):
        return
    _positive_dimension(shape, label)


def factor_dimension(shape: int | TensorShape | TensorUnitShape) -> int:
    if isinstance(shape, TensorShape):
        return shape.dimension
    if isinstance(shape, TensorUnitShape):
        return 1
    _positive_dimension(shape, "tensor factor dimension")
    return shape


@dataclass(frozen=True)
class TensorUnitValue(Generic[T]):
    """The canonical basis value 1 of the distinguished tensor unit object."""

    value: T

    def __post_init__(self) -> None:
        if isinstance(self.value, Fraction):
            valid = self.value == 1
        elif isinstance(self.value, GaussianRational):
            valid = self.value == GaussianRational(1)
        else:
            valid = False
        if not valid:
            raise ValueError("tensor-unit basis value must be the exact scalar one in Q or Q(i)")

    @property
    def dimension(self) -> int:
        return 1

    @property
    def shape(self) -> TensorUnitShape:
        return UNIT_SHAPE

    @property
    def entries(self) -> tuple[T, ...]:
        return (self.value,)


def _tensor_factor(
    value: Vector | TensorVector | TensorUnitValue,
) -> tuple[int | TensorShape | TensorUnitShape, tuple]:
    if isinstance(value, Vector):
        return value.dimension, value.entries
    if isinstance(value, TensorVector):
        return value.shape, value.entries
    if isinstance(value, TensorUnitValue):
        return UNIT_SHAPE, value.entries
    raise TypeError("tensor factors must be Vector, TensorVector, or TensorUnitValue values")


def _value_shape(value: Vector | TensorVector | TensorUnitValue) -> int | TensorShape | TensorUnitShape:
    if isinstance(value, Vector):
        return value.dimension
    if isinstance(value, TensorVector):
        return value.shape
    if isinstance(value, TensorUnitValue):
        return UNIT_SHAPE
    raise TypeError("expected Vector, TensorVector, or TensorUnitValue")


@dataclass(frozen=True)
class TensorVector(Generic[T]):
    """Coordinates on a recursively parenthesized tensor product.

    Every internal node is a pair of factors. Integer leaves carry dimensions.
    Recursive left-major flattening gives lexicographic order on all basis leaves.
    """

    left_dimension: int | TensorShape | TensorUnitShape
    right_dimension: int | TensorShape | TensorUnitShape
    entries: tuple[T, ...]

    def __init__(
        self,
        left_dimension: int | TensorShape | TensorUnitShape,
        right_dimension: int | TensorShape | TensorUnitShape,
        entries: tuple[T, ...] | list[T],
    ) -> None:
        _validate_factor_shape(left_dimension, "left tensor factor")
        _validate_factor_shape(right_dimension, "right tensor factor")
        canonical = tuple(entries)
        expected = factor_dimension(left_dimension) * factor_dimension(right_dimension)
        if len(canonical) != expected:
            raise ValueError(
                f"tensor vector requires {expected} entries, received {len(canonical)}"
            )
        scalar_type = type(canonical[0])
        if any(type(value) is not scalar_type for value in canonical):
            raise TypeError("all tensor-vector entries must belong to the same scalar type")
        object.__setattr__(self, "left_dimension", left_dimension)
        object.__setattr__(self, "right_dimension", right_dimension)
        object.__setattr__(self, "entries", canonical)

    @property
    def shape(self) -> TensorShape:
        return TensorShape(self.left_dimension, self.right_dimension)

    @property
    def dimension(self) -> int:
        return self.shape.dimension

    def flat_index(self, left_index: int, right_index: int) -> int:
        left_size = factor_dimension(self.left_dimension)
        right_size = factor_dimension(self.right_dimension)
        if isinstance(left_index, bool) or not isinstance(left_index, int):
            raise TypeError("left tensor index must be an integer")
        if isinstance(right_index, bool) or not isinstance(right_index, int):
            raise TypeError("right tensor index must be an integer")
        if not 0 <= left_index < left_size:
            raise IndexError(f"left tensor index {left_index} is out of range")
        if not 0 <= right_index < right_size:
            raise IndexError(f"right tensor index {right_index} is out of range")
        return left_index * right_size + right_index

    def coordinate(self, left_index: int, right_index: int) -> T:
        return self.entries[self.flat_index(left_index, right_index)]

    @classmethod
    def from_factors(
        cls,
        left: Vector[T] | TensorVector[T] | TensorUnitValue[T],
        right: Vector[T] | TensorVector[T] | TensorUnitValue[T],
    ) -> "TensorVector[T]":
        left_shape, left_entries = _tensor_factor(left)
        right_shape, right_entries = _tensor_factor(right)
        if type(left_entries[0]) is not type(right_entries[0]):
            raise TypeError("tensor factors must use the same scalar field")
        return cls(
            left_shape,
            right_shape,
            tuple(a * b for a in left_entries for b in right_entries),
        )

    def __add__(self, other: "TensorVector[T]") -> "TensorVector[T]":
        if not isinstance(other, TensorVector):
            return NotImplemented
        if self.shape != other.shape:
            raise ValueError("tensor-vector factor trees do not match for addition")
        if type(self.entries[0]) is not type(other.entries[0]):
            raise TypeError("tensor-vector addition requires the same scalar field")
        return TensorVector(
            self.left_dimension,
            self.right_dimension,
            tuple(a + b for a, b in zip(self.entries, other.entries)),
        )

    def scale(self, scalar: T) -> "TensorVector[T]":
        if type(scalar) is not type(self.entries[0]):
            raise TypeError("tensor-vector scaling requires its scalar field")
        return TensorVector(
            self.left_dimension,
            self.right_dimension,
            tuple(value * scalar for value in self.entries),
        )


def _map_domain_factor(value: LinearMap | TensorLinearMap) -> int | TensorShape:
    if isinstance(value, LinearMap):
        return value.domain_dimension
    if isinstance(value, TensorLinearMap):
        return TensorShape(
            _map_domain_factor(value.left),
            _map_domain_factor(value.right),
        )
    raise TypeError("tensor-map factors must be LinearMap or TensorLinearMap values")


def _map_codomain_factor(value: LinearMap | TensorLinearMap) -> int | TensorShape:
    if isinstance(value, LinearMap):
        return value.codomain_dimension
    if isinstance(value, TensorLinearMap):
        return TensorShape(
            _map_codomain_factor(value.left),
            _map_codomain_factor(value.right),
        )
    raise TypeError("tensor-map factors must be LinearMap or TensorLinearMap values")


@dataclass(frozen=True)
class TensorLinearMap(Generic[T]):
    """A recursively factored tensor product of finite-dimensional linear maps."""

    left: LinearMap[T] | TensorLinearMap[T]
    right: LinearMap[T] | TensorLinearMap[T]

    def __post_init__(self) -> None:
        valid = (LinearMap, TensorLinearMap)
        if not isinstance(self.left, valid) or not isinstance(self.right, valid):
            raise TypeError("tensor-map factors must be linear maps or tensor maps")
        if self.left.scalar_type is not self.right.scalar_type:
            raise TypeError("tensor-map factors must use the same scalar field")

    @property
    def scalar_type(self) -> type:
        return self.left.scalar_type

    @property
    def domain_left_dimension(self) -> int | TensorShape:
        return _map_domain_factor(self.left)

    @property
    def domain_right_dimension(self) -> int | TensorShape:
        return _map_domain_factor(self.right)

    @property
    def codomain_left_dimension(self) -> int | TensorShape:
        return _map_codomain_factor(self.left)

    @property
    def codomain_right_dimension(self) -> int | TensorShape:
        return _map_codomain_factor(self.right)

    @property
    def matrix(self) -> Matrix[T]:
        """Kronecker matrix in recursive left-major basis order."""
        return self.left.matrix.kronecker(self.right.matrix)

    def compose(self, other: "TensorLinearMap[T]") -> "TensorLinearMap[T]":
        """Return self ∘ other factorwise, preserving recursive map trees."""
        if not isinstance(other, TensorLinearMap):
            raise TypeError("tensor maps can only be composed with tensor maps")
        return TensorLinearMap(
            self.left.compose(other.left),
            self.right.compose(other.right),
        )

    @classmethod
    def identity(
        cls,
        left_dimension: int | TensorShape | TensorUnitShape,
        right_dimension: int | TensorShape | TensorUnitShape,
        one: T,
    ) -> "TensorLinearMap[T]":
        return cls(
            _identity_map_factor(left_dimension, one),
            _identity_map_factor(right_dimension, one),
        )

    def apply(self, vector: TensorVector[T]) -> TensorVector[T]:
        if not isinstance(vector, TensorVector):
            raise TypeError("tensor maps act on TensorVector values")
        if (
            vector.left_dimension != self.domain_left_dimension
            or vector.right_dimension != self.domain_right_dimension
        ):
            raise ValueError(
                "tensor-map domain factors do not match tensor-vector factor trees"
            )
        if type(vector.entries[0]) is not self.scalar_type:
            raise TypeError("tensor-map argument must use the map's scalar field")
        column = Matrix(tuple((value,) for value in vector.entries))
        output = self.matrix @ column
        return TensorVector(
            self.codomain_left_dimension,
            self.codomain_right_dimension,
            tuple(row[0] for row in output.data),
        )


def _identity_map_factor(shape: int | TensorShape | TensorUnitShape, one: T):
    if isinstance(shape, TensorShape):
        return TensorLinearMap(
            _identity_map_factor(shape.left, one),
            _identity_map_factor(shape.right, one),
        )
    return LinearMap.identity(factor_dimension(shape), one)


@dataclass(frozen=True)
class TensorSpaceMap:
    """A basis permutation between recursively factored finite tensor spaces.

    index_map[source_index] is the target coordinate receiving that basis vector.
    """

    domain_shape: int | TensorShape | TensorUnitShape
    codomain_shape: int | TensorShape | TensorUnitShape
    index_map: tuple[int, ...]

    def __post_init__(self) -> None:
        domain_size = factor_dimension(self.domain_shape)
        codomain_size = factor_dimension(self.codomain_shape)
        if domain_size != codomain_size:
            raise ValueError("structural tensor isomorphisms must preserve dimension")
        if not isinstance(self.index_map, (tuple, list)):
            raise TypeError("structural tensor map indices must be a tuple or list")
        index_map = tuple(self.index_map)
        if any(type(index) is not int for index in index_map):
            raise TypeError("structural tensor map indices must be integers, not booleans")
        if len(index_map) != domain_size:
            raise ValueError("structural tensor map has the wrong permutation length")
        if set(index_map) != set(range(codomain_size)):
            raise ValueError("structural tensor map indices must form a permutation")
        object.__setattr__(self, "index_map", index_map)

    @property
    def dimension(self) -> int:
        return factor_dimension(self.domain_shape)

    @classmethod
    def identity(cls, shape: int | TensorShape | TensorUnitShape) -> "TensorSpaceMap":
        size = factor_dimension(shape)
        return cls(shape, shape, tuple(range(size)))

    @classmethod
    def left_unitor(cls, right: int | TensorShape | TensorUnitShape) -> "TensorSpaceMap":
        """lambda_V : I tensor V -> V in canonical unit-basis coordinates."""
        domain = TensorShape(UNIT_SHAPE, right)
        return cls(domain, right, tuple(range(domain.dimension)))

    @classmethod
    def right_unitor(cls, left: int | TensorShape | TensorUnitShape) -> "TensorSpaceMap":
        """rho_V : V tensor I -> V in canonical unit-basis coordinates."""
        domain = TensorShape(left, UNIT_SHAPE)
        return cls(domain, left, tuple(range(domain.dimension)))

    @classmethod
    def associator(
        cls,
        left: int | TensorShape | TensorUnitShape,
        middle: int | TensorShape | TensorUnitShape,
        right: int | TensorShape | TensorUnitShape,
    ) -> "TensorSpaceMap":
        """Canonical alpha: (A⊗B)⊗C -> A⊗(B⊗C).

        Under recursive left-major leaf indexing, both bracketings enumerate
        (i,j,k) in the same order, so this associator has identity coordinates.
        Its domain and codomain trees remain distinct and explicit.
        """
        domain = TensorShape(TensorShape(left, middle), right)
        codomain = TensorShape(left, TensorShape(middle, right))
        return cls(domain, codomain, tuple(range(domain.dimension)))

    @classmethod
    def swap(
        cls,
        left: int | TensorShape | TensorUnitShape,
        right: int | TensorShape | TensorUnitShape,
    ) -> "TensorSpaceMap":
        """Symmetry A⊗B -> B⊗A with (i,j) mapped to (j,i)."""
        left_size = factor_dimension(left)
        right_size = factor_dimension(right)
        domain = TensorShape(left, right)
        codomain = TensorShape(right, left)
        permutation = tuple(
            j * left_size + i
            for i in range(left_size)
            for j in range(right_size)
        )
        return cls(domain, codomain, permutation)

    def tensor(self, other: "TensorSpaceMap") -> "TensorSpaceMap":
        """Tensor two structural maps with the same recursive basis convention."""
        if not isinstance(other, TensorSpaceMap):
            raise TypeError("tensoring structural maps requires another TensorSpaceMap")
        right_domain_size = factor_dimension(other.domain_shape)
        right_codomain_size = factor_dimension(other.codomain_shape)
        permutation = tuple(
            self.index_map[i] * right_codomain_size + other.index_map[j]
            for i in range(factor_dimension(self.domain_shape))
            for j in range(right_domain_size)
        )
        return TensorSpaceMap(
            TensorShape(self.domain_shape, other.domain_shape),
            TensorShape(self.codomain_shape, other.codomain_shape),
            permutation,
        )

    def compose(self, inner: "TensorSpaceMap") -> "TensorSpaceMap":
        """Return self ∘ inner."""
        if not isinstance(inner, TensorSpaceMap):
            raise TypeError("structural maps can only compose with structural maps")
        if inner.codomain_shape != self.domain_shape:
            raise ValueError("structural-map composition endpoints do not match")
        return TensorSpaceMap(
            inner.domain_shape,
            self.codomain_shape,
            tuple(self.index_map[index] for index in inner.index_map),
        )

    def inverse(self) -> "TensorSpaceMap":
        inverse = [0] * self.dimension
        for source, target in enumerate(self.index_map):
            inverse[target] = source
        return TensorSpaceMap(
            self.codomain_shape,
            self.domain_shape,
            tuple(inverse),
        )

    def apply(
        self,
        value: Vector[T] | TensorVector[T] | TensorUnitValue[T],
    ) -> Vector[T] | TensorVector[T] | TensorUnitValue[T]:
        if _value_shape(value) != self.domain_shape:
            raise ValueError("structural-map domain does not match value factor tree")
        output = [None] * self.dimension
        for source, target in enumerate(self.index_map):
            output[target] = value.entries[source]
        coordinates = tuple(output)
        if isinstance(self.codomain_shape, TensorShape):
            return TensorVector(
                self.codomain_shape.left,
                self.codomain_shape.right,
                coordinates,
            )
        if isinstance(self.codomain_shape, TensorUnitShape):
            return TensorUnitValue(coordinates[0])
        return Vector(coordinates)

    def matrix(self, one: T) -> Matrix[T]:
        """Return the exact permutation matrix in codomain-by-domain convention."""
        zero = one * 0
        rows = [[zero for _ in range(self.dimension)] for _ in range(self.dimension)]
        for source, target in enumerate(self.index_map):
            rows[target][source] = one
        return Matrix(rows)
