"""Verify block multiplication and trace preservation on exact matrices."""

from fractions import Fraction
from arithion.domains.matrix import BlockMatrix, Matrix

def m(rows):
    return Matrix([[Fraction(value) for value in row] for row in rows])

def main() -> None:
    a = BlockMatrix(((m([[1, 2], [0, 1]]), m([[0, 1], [1, 0]])),
                     (m([[2, 0], [0, 1]]), m([[1, 0], [3, 1]]))))
    b = BlockMatrix(((m([[1, 0], [1, 1]]), m([[2, 1], [0, 1]])),
                     (m([[0, 1], [1, 0]]), m([[1, 2], [0, 1]]))))
    lhs = (a @ b).flatten()
    rhs = a.flatten() @ b.flatten()
    trace_by_blocks = a.block_trace()
    trace_after_flattening = a.flatten().trace()
    checks = {
        "flattening_preserves_multiplication": lhs == rhs,
        "block_trace_equals_flattened_trace": trace_by_blocks == trace_after_flattening,
        "flattened_shape_is_4_by_4": lhs.shape == (4, 4),
    }
    for name, passed in checks.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")
    if not all(checks.values()):
        raise SystemExit(1)
    print("trace =", trace_by_blocks)

if __name__ == "__main__":
    main()
