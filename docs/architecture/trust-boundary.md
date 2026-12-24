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

## Conditional proof kernel v0.2 and proof object v2

Version 0.2 is separate; it does not alter the v0.1 kernel, proof-object v1, or v0.1 independent verifier.

- `arithion.core.proof_kernel_v2` implements the v0.2 rules over exact rational pairs, indexed variables, and an immutable ordered assumption context.
- `arithion.core.proof_object_v2` implements a strict canonical UTF-8 JSON envelope. Its digest covers the variable table, ordered assumptions, statement, proof tree, and exact kernel identifier.
- `arithion.core.independent_proof_verifier_v2` independently parses and verifies v2 proof objects using `fractions.Fraction`. It imports neither the primary v0.2 checker nor the primary v0.2 codec.
- Both verifiers enforce canonical encodings, allow-listed proof/expression tags, exact indices, depth and combined node limits, integer digit limits, byte limits, and exact statement/proof correspondence. Differential tests exercise every proof rule, generated contexts, generated closed arithmetic expressions, and shared adversarial cases.

A non-empty assumption context produces a conditional result. The checker verifies that the derivation follows from the referenced assumptions; it does not establish those assumptions, prove the context consistent, or discharge premises. The complete context must remain attached to the returned proof. Evidence label: **CONDITIONALLY-KERNEL-CHECKED (Q-EQUALITY v0.2)**. With an empty context, the accepted fragment may be reported as **KERNEL-CHECKED (Q-EQUALITY v0.2)**.

`Arithion.QEqualityContext.sound` proves soundness of the abstract Lean derivation calculus for every rational assignment satisfying the context. This theorem does not verify either Python implementation, either JSON parser, or Python-to-Lean correspondence. AxiomAudit reports `[propext, Classical.choice, Quot.sound]` for `normalizesTo_sound`, `eval_eq_default_of_closed`, and `sound`. The Python checker, codec, and independent verifier remain in the trusted computing base.

The v0.1 and v0.2 wire formats are intentionally disjoint. A v1 reader must not accept v2 objects; a v2 reader must not accept v1 objects. SHA-256 provides integrity against content changes but is not authentication, a signature, or evidence that assumptions are true.

## Algebraic and finite-dimensional declarations

Q and Q(i) field laws remain ASSUMED. The Boolean semiring, S3, and matrix-ring models carry explicit assumed profiles for test purposes.

Finite indices, vectors, matrices, matrix-backed linear maps, recursive tensor values, the distinguished tensor unit, and structural tensor maps carry exact dimensions, scalar domains, and factor trees. The checker rejects inconsistent index sizes, vector dimensions, map domains/codomains, tensor-factor trees, and scalar fields before evaluation.

The tensor implementation uses recursive left-major basis order and exact Kronecker matrices. The associator, symmetry, and unitors are explicit structural maps with exact inverses. The suite checks the pentagon, both hexagons, symmetry naturality, unitor naturality, and the triangle identity for finite examples. These results are classified as FINITE_TESTED. They do not prove universal tensor-product or universal coherence laws.

## Numerical semantics and optimization (M4)

The numerical modules are separate interpretations and do not extend the exact core-term grammar or serialization.

- Rational intervals are non-empty closed intervals with exact Q endpoints. The implemented arithmetic operations compute exact interval bounds. Division rejects every denominator interval containing zero.
- The software binary model is parameterized by significand precision and the minimum/maximum normal exponent. Its context selects one of four explicit rounding modes. It supports subnormals and gradual underflow; it is finite-only, raises on rounded overflow, and does not model NaN, infinities, or signed zero. Python float is neither an input domain nor an implementation shortcut.
- Constant folding is limited to closed scalar Add/Mul nodes over Q and Q(i). The optimizer does not reassociate expressions or rewrite matrices, tensors, functions, intervals, or binary floating-point values. Each rewrite certificate identifies a path in the evolving term and an exact rule. The verifier recomputes the scalar operation, checks the output type, replays certificates in order, and verifies the final term's type.
- These certificates establish the validity of the specific supported constant-folding steps by exact computation. They are not Lean theorems about arbitrary optimizer transformations. No general optimizer correctness theorem is claimed.
- Benchmarks keep exact rational, interval, and approximate binary-floating workloads separate. Timings are empirical measurements and are not CI gates or mathematical evidence.

## Mathematical libraries and operator backends (M5)

The M5 libraries are executable finite Python models. Their exact arithmetic and regression checks do not establish universal theorems and are not covered by the existing Lean formalization.

- Finite graphs use an explicit vertex order and simple undirected edges. Graph distances define the implemented finite locality predicate. The integer Laplacian is the exact matrix D - A.
- Finite simplicial complexes are generated from maximal non-empty faces. Oriented boundary matrices use the declared vertex order; the chain condition ∂² = 0 is checked by exact integer matrix composition for each represented complex.
- FiniteGroup exhaustively validates the supplied finite multiplication table. This certifies the supplied finite table by enumeration, not a theorem about a group family. SU2Element independently checks exact unitarity and determinant one over Q(i).
- GaugeConnection assigns one link to each canonical graph edge. Reverse transport is the inverse link. Holonomy uses the documented left-to-right path convention; gauge covariance is regression-checked on finite paths.
- Schur complements use exact Gauss–Jordan inversion over Q or Q(i). A singular eliminated block is rejected. No positivity or well-posedness property is inferred from the calculation.
- LocalOperator enforces a graph-distance support bound. Boundary response is the Schur complement after eliminating interior coordinates.
- Recursive gluing uses an explicit additive convention: patch matrix contributions are summed after shared boundary vertices are identified. Those shared vertices become internal and are eliminated in the final response. This is not a general gluing theorem.

All M5 libraries are CPU-only. There is no GPU/distributed implementation, no continuum gauge theory, no PDE solver, and no universal formal proof of these Python algorithms.

## Evidence labels

- SPECIFIED — stated in a specification.
- IMPLEMENTED — executable implementation exists.
- TESTED — regression tests exercise the implementation.
- FINITE_TESTED — finite cases checked; no universal theorem follows.
- EXACT-COMPUTATION — finite computation performed in exact arithmetic.
- CERTIFICATE-CHECKED — a designated checker validated a certificate.
- KERNEL-CHECKED — accepted by the explicitly named Arithion proof-kernel version and fragment, with an empty assumption context.
- CONDITIONALLY-KERNEL-CHECKED — accepted under the explicitly retained non-empty v0.2 assumption context; the premises are not independently established.
- FORMALLY-PROVED — reserved for a proof object accepted by a designated formal kernel with its trust assumptions stated.
- NUMERICALLY-APPROXIMATED — result depends on approximate arithmetic.
- OPEN — not established.

Passing unit tests is not FORMALLY-PROVED. The Python implementation is a reference semantics and regression target; the rational proof checker is a small trusted component, but it has not itself been verified in a smaller kernel.
