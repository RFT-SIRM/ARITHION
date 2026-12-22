# Development roadmap

This roadmap tracks implementation milestones, not claims about completed mathematical results.

## M0 — semantic bootstrap

- [x] Separate specifications, architecture notes, implementation, examples, and tests.
- [x] Implement exact Q and Q(i).
- [x] Implement finite matrices and block matrices.
- [x] Implement typed expression core and type-check-before-evaluate semantics.
- [x] Add exact SU(2) and block-flattening examples.
- [x] Add reproducible CI.

## M1 — algebraic and finite-dimensional structures

- [x] Compositional algebraic signatures with explicit law profiles.
- [x] Exact vectors, matrices, and matrix-backed linear maps over Q and Q(i).
- [x] Recursive tensor factors, Kronecker maps, associators, symmetries, and unitors.
- [x] Finite exact pentagon, hexagon, naturality, and triangle regression checks.
- [x] Distinguished tensor-unit object and canonical bases.
- [x] Canonical serialization v1 for supported values, types, and terms.
- [ ] Add zero-dimensional finite spaces if required by later constructions.

## M2 — source language and elaboration

- [x] Case-sensitive identifiers, lexical scope, non-recursive `let`, shadowing, and unresolved-name semantics in the core IR.
- [x] Typed variables, local bindings, first-class function types, lambda abstractions, and call-by-value application.
- [x] Immutable closures and versioned function/type serialization.
- [x] Source v0.1 grammar, immutable AST, bounded parser, exact rational literals, source spans, and structured diagnostics.
- [ ] Resolve explicit module sets deterministically; reject missing, duplicate, ambiguous, and cyclic imports.
- [ ] Topologically resolve declaration dependencies and reject recursive declarations.
- [ ] Lower source declarations and expressions into existing typed IR.
- [ ] Re-check every elaborated declaration and final program with `infer` before evaluation.
- [ ] Prove source-to-IR preservation before classifying elaboration as proof-checked.

## M3 — proof objects and checker

- [x] Closed rational equality judgment and primitive proof rules.
- [x] Independent rational equality checker and canonical proof-object v1.
- [x] Independent Fraction-based audit verifier and conformance tests.
- [x] Bounded arithmetic, adversarial parser tests, and shared resource limits.
- [x] Lean 4 soundness development for the closed Q-equality derivations.
- [x] Lean rational-pair operation correspondence and explicit axiom audit.
- [x] Public content-addressed provenance records; explicitly unsigned.
- [ ] Extend beyond closed Q equality only after a new specification and soundness argument.

**Trust boundary:** no general field, matrix, tensor, SU(2), or physical theorem is certified by the Q-equality proof fragment. Python implementation tests are not source-refinement proofs.

## M4 — exact and approximate execution

- Add interval arithmetic and explicit floating-point formats with rounding contracts.
- Add semantics-preserving optimizations with tests or checkable rewrite certificates.
- Benchmark exact and approximate workloads separately.

## M5 — mathematical libraries and backends

- Recursive graphs and simplicial complexes.
- SU(2), finite groups, gauge connections, and ordered holonomy products.
- Block operators, Schur complements, boundary response, locality, and recursive gluing.
- CPU first; GPU/distributed execution only after a semantic and performance case is demonstrated.
