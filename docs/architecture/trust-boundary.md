# Trust boundary and evidence policy

Arithion distinguishes concrete computation from proof of a general mathematical theorem.

## Intended trust model

- The rational proof checker in \`arithion.core.proof_kernel\` is an initial, deliberately limited trusted component. It checks closed rational equalities only.
- Elaborators, optimizers, and code generators are not trusted to assert theorems. Their output must eventually be checked or justified by independent certificates.
- The exact interpreter computes finite values in explicit exact domains. It can establish a concrete equality after evaluation, not a universally quantified theorem.
- Approximate backends must identify their arithmetic model and error contract. Approximate values cannot be silently coerced into exact values.

## Proof kernel v0.1

The kernel accepts closed expressions over Q and proof objects for equality. Primitive rules are reflexivity, symmetry, transitivity, additive congruence, multiplicative congruence, negation congruence, and exact rational normalization. It has no variables, hypotheses, binders, quantifiers, abstract algebraic axioms, or tensor propositions.

The checker is independent of the executable evaluator, typed IR checker, canonical serializer, matrix implementation, and algebraic-law registry. It uses exact integer arithmetic and gcd. It imposes depth, node-count, and integer-size limits and rejects unknown proof/expression node classes.

The Lean 4 development in `formalization/Arithion/QEquality.lean` defines the closed-expression semantics and the seven indexed derivation constructors, then proves the derivation soundness theorem. The companion `CanonicalRational.lean` and `PairRefinement.lean` formalize the rational-pair representation and prove that pair addition, cross-cancelled multiplication, negation, and recursive expression evaluation preserve Lean `Rat` denotation. The Python checker and Python integer/gcd semantics remain in the trusted computing base: the Lean development has not yet established source-level refinement of the Python implementation. The Python checker's executable acceptance label remains KERNEL-CHECKED (Q-EQUALITY v0.1); the Lean theorems are formal proofs within Lean's stated trust assumptions.

The explicit CI axiom audit reports `[propext, Classical.choice, Quot.sound]` for `normalizesTo_sound`, `sound`, `canonical_normalization_sound`, `addPair_toRat`, `multiplyPair_toRat`, and `evalPairExpr_toExpr`. `negatePair_toRat` has no reported axiom dependencies. These observed dependencies are part of the theorem trust boundary; the results must not be described as axiom-free.

Portable proof object v1 records the proposition, proof tree, exact kernel identifier, and a SHA-256 integrity digest. Decoding checks the digest and then reruns the kernel; the digest is not a signature and is not evidence of truth by itself. Its grammar is separate from core data serialization.

## Algebraic and finite-dimensional declarations

Q and Q(i) field laws remain ASSUMED. The Boolean semiring, S3, and matrix-ring models carry explicit assumed profiles for test purposes.

Finite indices, vectors, matrices, matrix-backed linear maps, recursive tensor values, the distinguished tensor unit, and structural tensor maps carry exact dimensions, scalar domains, and factor trees. The checker rejects inconsistent index sizes, vector dimensions, map domains/codomains, tensor-factor trees, and scalar fields before evaluation.

The tensor implementation uses recursive left-major basis order and exact Kronecker matrices. The associator, symmetry, and unitors are explicit structural maps with exact inverses. The suite checks the pentagon, both hexagons, symmetry naturality, unitor naturality, and the triangle identity for finite examples. These results are classified as FINITE_TESTED. They do not prove universal tensor-product or universal coherence laws.

## Evidence labels

- SPECIFIED — stated in a specification.
- IMPLEMENTED — executable implementation exists.
- TESTED — regression tests exercise the implementation.
- FINITE_TESTED — finite cases checked; no universal theorem follows.
- EXACT-COMPUTATION — finite computation performed in exact arithmetic.
- CERTIFICATE-CHECKED — a designated checker validated a certificate.
- KERNEL-CHECKED — accepted by the explicitly named Arithion proof-kernel version and fragment.
- FORMALLY-PROVED — reserved for a proof object accepted by a designated formal kernel with its trust assumptions stated.
- NUMERICALLY-APPROXIMATED — result depends on approximate arithmetic.
- OPEN — not established.

Passing unit tests is not FORMALLY-PROVED. The Python implementation is a reference semantics and regression target; the rational proof checker is a small trusted component, but it has not itself been verified in a smaller kernel.
