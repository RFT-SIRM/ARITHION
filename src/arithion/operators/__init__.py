"""Finite block operators, locality, Schur reduction, and recursive gluing."""

from arithion.operators.block import BlockOperator
from arithion.operators.gluing import GluingTree, OperatorPatch, glue_patches, recursive_boundary_response
from arithion.operators.locality import LocalOperator
from arithion.operators.schur import (
    BoundaryResponse, SchurComplement, SingularMatrixError, inverse_exact, schur_complement,
)

__all__ = [
    "BlockOperator", "BoundaryResponse", "GluingTree", "LocalOperator",
    "OperatorPatch", "SchurComplement", "SingularMatrixError", "glue_patches",
    "inverse_exact", "recursive_boundary_response", "schur_complement",
]
