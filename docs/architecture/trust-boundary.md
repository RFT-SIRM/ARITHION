# Trust boundary and evidence policy

Arithion distinguishes concrete computation from proof of a general mathematical theorem.

## Intended trust model

- The proof checker is intended to be the minimal component that decides whether a proof object is valid; it is not yet implemented.
- Elaborators, optimizers, and code generators are not trusted to assert theorems. Their output must eventually be checked or justified by independent certificates.
- The exact interpreter computes finite values in explicit exact domains. It can establish a concrete equality after evaluation, not a universally quantified theorem.
- Approximate backends must identify their arithmetic model and error contract. Approximate values cannot be silently coerced into exact values.

## Algebraic and finite-dimensional declarations

Q and Q(i) field laws remain ASSUMED. The Boolean semiring, S3, and matrix-ring models carry explicit assumed profiles for test purposes.

Finite indices, vectors, matrices, matrix-backed linear maps, and two-factor tensor values carry cardinalities, dimensions, and scalar domains in their types. The checker rejects inconsistent finite-index sizes, vector dimensions, map domains/codomains, tensor-factor types, and scalar fields before evaluation.

The tensor implementation uses an explicit left-major basis order and an exact Kronecker matrix. Tests check finite matrix entries, simple-tensor identities, arbitrary tensor-vector application, identity maps, factorwise composition, and type rejection. These establish regression evidence only. They do not prove the universal tensor-product construction or category-theoretic coherence laws.

## Evidence labels

- SPECIFIED — stated in a specification.
- IMPLEMENTED — executable implementation exists.
- TESTED — regression tests exercise the implementation.
- FINITE_TESTED — finite cases checked; no universal theorem follows.
- EXACT-COMPUTATION — finite computation performed in exact arithmetic.
- CERTIFICATE-CHECKED — a designated checker validated a certificate.
- FORMALLY-PROVED — a proof object accepted by a designated proof kernel.
- NUMERICALLY-APPROXIMATED — result depends on approximate arithmetic.
- OPEN — not established.

Passing unit tests is not FORMALLY-PROVED. The Python implementation is a reference semantics and regression target, not a trusted proof kernel. No claim is made that it can validate arbitrary theorem certificates.
