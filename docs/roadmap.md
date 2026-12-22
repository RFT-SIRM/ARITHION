# Development roadmap

This roadmap tracks implementation milestones, not claims about completed mathematical results.

## M0 — semantic bootstrap

- [x] Separate overview, specification, architecture notes, implementation, examples, and tests.
- [x] Implement exact Q and Q(i).
- [x] Implement finite matrices and block matrices.
- [x] Implement a typed expression core and type-check-before-evaluate semantics.
- [x] Add exact SU(2) and block-flattening examples.
- [x] Add reproducible CI.

## M1 — algebraic and finite-dimensional structures

- [x] Implement compositional semigroup, monoid, group, abelian-group, commutative-monoid, semiring, ring, and field signatures.
- [x] Require explicit law profiles and preserve noncommutative multiplication.
- [x] Add a Boolean semiring without additive inverses.
- [x] Declare Q and Q(i) field laws as ASSUMED.
- [x] Add finite-sample law checkers that do not claim universal proofs.
- [x] Add typed matrix adjoint.
- [x] Add zero-based Fin(n) indices for n > 0.
- [x] Add exact dimension-checked vectors over Q and Q(i).
- [x] Add matrix-backed finite-dimensional linear maps, application, composition, and identities.
- [x] Add typed IR for vector indexing, scalar scaling, map application, and map composition.
- [x] Add factor-preserving finite tensor-vector and tensor-map types.
- [x] Add simple tensor construction and arbitrary tensor-vector coordinate storage.
- [x] Add the left-major Kronecker product consistent with tensor coordinates.
- [x] Add exact tensor-map application, identity, and factorwise composition.
- [x] Add typed tensor IR, exact examples, and Q/Q(i) regression coverage.
- [x] Extend tensor-vector and tensor-map types to recursive binary factor trees.
- [x] Add recursive tensor coordinates, Kronecker maps, identity maps, and factorwise composition.
- [x] Add explicit associator and symmetry maps with inverse operations.
- [x] Add finite exact pentagon and both hexagon coherence checks.
- [x] Add finite symmetry-naturality check and typed structural-map evaluation.
- [x] Add a distinguished tensor-unit object separate from Vector(1,T).
- [x] Add exact canonical unit bases over Q and Q(i).
- [x] Add left and right unitor maps and exact inverses.
- [x] Add finite unitor-naturality and triangle-identity checks.
- [x] Add canonical serialization v1 for supported exact values, types, and typed terms.
- [ ] Add zero-dimensional finite spaces if required by later constructions.

**Acceptance:** tensor factor trees and the distinguished unit object are preserved by types and runtime values; recursive left-major coordinate order is shared by tensor vectors and Kronecker matrices. Associators, symmetries, unitors, their inverses, pentagon, hexagon, naturality, and triangle checks are finite exact regression evidence, not universal formal theorems.

## M2 — source language and elaboration

- [x] Specify case-sensitive identifiers, lexical scope, non-recursive `let`, shadowing, and unresolved-name errors.
- [x] Add `Var`/`Let` with explicit typing/runtime environments; preserve term v1 and add strict term-only v2.
- [x] Add structural first-class function types, lambda abstractions, and call-by-value application.
- [x] Implement immutable lexical closures that capture exactly free variables excluding the parameter.
- [x] Reject function extensional equality; exclude recursive bindings and general recursion.
- [x] Add type-only v2 and term-only v3 serialization; preserve v1/v2 and reject runtime closure serialization.
- [x] Specify source identifiers, module/declaration grammar, imports, types, expression precedence, source spans, diagnostics, and parser resource limits.
- [x] Add an immutable source AST and bounded v0.1 parser with exact rational literals.
- [ ] Resolve explicit module sets deterministically; reject missing, duplicate, ambiguous, and cyclic imports.
- [ ] Topologically resolve declaration dependencies and reject recursive declarations.
- [ ] Lower source declarations and expressions into the existing typed IR without adding ad hoc core terms.
- [ ] Re-check every elaborated declaration and final program with `infer` before evaluation.
- [ ] Prove a source-to-IR preservation theorem before classifying elaboration as proof-checked.

## M3 — proof objects and checker

- [x] Specify the closed rational equality judgment and primitive proof rules (proof kernel v0.1).
- [x] Implement an independent checker for the closed rational equality fragment.
- [x] Add exact normalization certificates, adversarial tests, and resource limits.
- [x] Add a separate canonical proof-object v1 format bound to the exact Q-equality kernel identifier.
- [x] Add an independent Fraction-based audit verifier and cross-implementation conformance tests.
- [x] Bound intermediate arithmetic and make decimal wire conversion independent of the process-wide integer-string limit.
- [x] Formalize the closed Q-equality semantics and seven proof constructors in Lean 4; prove soundness of the formal derivation relation.
- [x] Specify and test the finite correspondence cases for Python rational-pair arithmetic and the four expression constructors against an independent Fraction oracle; this is regression evidence, not formal refinement.
- [x] Prove in Lean that the canonical-pair addition, cross-cancelled multiplication, negation, and recursive expression mapping preserve rational denotation.
- [x] Complete an independent review of the checker's arithmetic and proof-object parser boundary, including shared node-budget rejection in both verifiers.
- [x] Record the source revision and checker provenance in a public, content-addressed GitHub record linked to successful CI; the record is explicitly unsigned.
- [ ] Extend beyond closed Q equalities only after a new soundness argument and specification.

**Acceptance:** only the explicitly specified Q-equality fragment may receive KERNEL-CHECKED (Q-EQUALITY v0.1). Until a formal proof is accepted by a designated formal kernel, the Python checker remains in the trusted computing base. The proof-object digest detects corruption but is not a signature. No abstract field, matrix, tensor, SU(2), or physical theorem is certified by this milestone.


The provenance JSON records the exact code revision, relevant Git blob identifiers, CI run, toolchains, build commands, outcomes, and axiom dependencies. It is a public external anchor, not a cryptographic signature.

## M4 — exact and approximate execution

- Add interval arithmetic and explicit floating-point formats with rounding contracts.
- Add semantics-preserving optimizations with tests or checkable rewrite certificates.
- Benchmark exact and approximate workloads separately.

## M5 — mathematical libraries and backends

- Recursive graphs and simplicial complexes.
- SU(2), finite groups, gauge connections, and ordered holonomy products.
- Block operators, Schur complements, boundary response, locality, and recursive gluing.
- CPU first; GPU/distributed execution only after a semantic and performance case is demonstrated.

**Acceptance:** every library has independent mathematical specifications, reusable tests, and a clear proof/evidence boundary. Research-specific theorems remain in their source repositories until a pinned import or a new proof is established.
