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
- [ ] Extend tensor factor types to recursive nested tensor trees.
- [ ] Add explicit associator and swap/permutation isomorphisms with finite coherence checks.
- [ ] Add zero-dimensional finite spaces if required by later constructions.
- [ ] Add canonical serialization for exact values and typed terms.
- [ ] Add law witnesses backed by a trusted proof-certificate checker.

**Acceptance:** dimensions, index cardinalities, and scalar domains are checked before evaluation. Tensor factors remain represented in the type, and coordinate order is shared by simple tensors and Kronecker matrices. The current two-factor implementation is finite and executable; recursive factors and coherence maps remain open. Finite regressions remain distinct from universal proofs. Formal law witnesses and the trusted checker remain open.

## M2 — source language and elaboration

- Select stable surface syntax only after core types and IR settle.
- Add modules, declarations, functions, local bindings, and structured diagnostics.
- Elaborate source programs into typed core terms.

## M3 — proof objects and checker

- Specify a compact certificate format independent of optimizer and execution backends.
- Implement a small checker for a limited fragment.
- Record theorem statement, assumptions, source revision, checker version, and certificate digest.

## M4 — exact and approximate execution

- Add interval arithmetic and explicit floating-point formats with rounding contracts.
- Add semantics-preserving optimizations with tests or checkable rewrite certificates.
- Benchmark exact and approximate workloads separately.

## M5 — mathematical libraries and backends

- Recursive finite graphs and simplicial complexes.
- SU(2), finite groups, gauge connections, and ordered holonomy products.
- Block operators, Schur complements, boundary response, locality, and recursive gluing.
- CPU first; GPU/distributed execution only after a semantic and performance case is demonstrated.

**Acceptance:** every library has independent mathematical specifications, reusable tests, and a clear proof/evidence boundary. Research-specific theorems remain in their source repositories until a pinned import or a new proof is established.
