"""Exact SU(2) calculations over Q(i), using the general matrix core."""

from fractions import Fraction
from arithion.domains.gaussian import GaussianRational as QI
from arithion.domains.matrix import Matrix

def su2(a: QI, b: QI) -> Matrix[QI]:
    """Return [[a,b],[-conj(b),conj(a)]] after checking |a|^2+|b|^2=1."""
    if a.norm_squared() + b.norm_squared() != 1:
        raise ValueError("SU(2) parameters must satisfy |a|^2 + |b|^2 = 1")
    return Matrix(((a, b), (-b.conjugate(), a.conjugate())))

def main() -> None:
    u = su2(QI(Fraction(3, 5)), QI(0, Fraction(4, 5)))
    v = su2(QI(Fraction(5, 13)), QI(Fraction(12, 13)))
    product = u @ v
    identity = Matrix.identity(2, QI(1))
    checks = {
        "u_dagger_u_is_identity": u.conjugate_transpose() @ u == identity,
        "v_dagger_v_is_identity": v.conjugate_transpose() @ v == identity,
        "product_is_unitary": product.conjugate_transpose() @ product == identity,
        "rotations_are_noncommuting": u @ v != v @ u,
        "det_u_is_one": u.determinant_2x2() == QI(1),
        "det_v_is_one": v.determinant_2x2() == QI(1),
        "det_product_is_one": product.determinant_2x2() == QI(1),
    }
    for name, passed in checks.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")
    if not all(checks.values()):
        raise SystemExit(1)
    print("product =", product)

if __name__ == "__main__":
    main()
