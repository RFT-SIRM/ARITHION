# Development roadmap

This roadmap tracks implementation milestones, not claims about completed mathematical results.

## M0 — semantic bootstrap

- [x] Separate human-facing overview, language specification, architecture notes, implementation, examples, and tests.
- [x] Implement exact Q and Q(i) values.
- [x] Implement finite matrices with dimensions in their types.
- [x] Implement a small typed expression core and type-check-before-evaluate semantics.
- [x] Add exact SU(2) and block-flattening examples.
- [x] Add a reproducible CI job.

## M1 — algebraic interfaces

- [x] Implement compositional semigroup, monoid, group, abelian-group, commutative-monoid, semiring, ring, and field signatures.
- [x] Require explicit law profiles; do not infer associativity, distributivity, commutativity, or inverses from the presence of operations.
- [x] Preserve noncommutative multiplication in group and ring interfaces.
- [x] Add a Boolean semiring model without additive inverses.
- [x] Reject the degenerate zero-equals-one structure as a field.
- [x] Declare exact Q and Q(i) field models with law status ASSUMED.
- [x] Add finite-sample checkers whose output is explicitly not a universal proof.
- [x] Add typed matrix adjoint to the core IR.
- [ ] Add typed vectors, finite index sets, linear maps, and tensor products.
- [ ] Add canonical serialization for exact values and typed terms.
- [ ] Add law witnesses backed by a trusted proof-certificate checker.

**Acceptance:** every algebraic law is either explicitly assumed, left open, or later backed by an accepted proof certificate; no law is inferred from a handful of tests. The executable signatures and finite regressions are implemented. Formal law witnesses and the trusted checker remain open.

## M2 — source language and elaboration

- Choose a stable surface syntax only after the core types and IR settle.
- Implement modules, declarations, functions, local bindings, and structured error messages.
- Elaborate source programs into the typed core; keep source locations in diagnostics, not in mathematical term identity.

**Acceptance:** parser/elaborator tests demonstrate that distinct source spellings with the same meaning elaborate to the same canonical typed term where intended.

## M3 — proof objects and checker

- Specify a compact certificate format independent of the optimizer and execution backends.
- Implement a small checker for a deliberately limited fragment.
- Add proof provenance: theorem statement, assumptions, source revision, checker version, and certificate digest.

**Acceptance:** malformed or altered certificates are rejected; positive examples are independently checked; the trusted computing base is documented and minimized.

## M4 — exact and approximate execution

- Add interval arithmetic and explicit floating-point formats with rounding contracts.
- Add optimizer passes only with semantics-preservation tests or checkable rewrite certificates.
- Benchmark exact and approximate workloads separately.

**Acceptance:** every backend declares its arithmetic model; no approximate result is labelled exact; benchmark inputs and environment are recorded.

## M5 — mathematical libraries and backends

- Recursive finite graphs and simplicial complexes.
- SU(2), finite groups, gauge connections, and ordered holonomy products.
- Block operators, Schur complements, boundary response, locality, and recursive gluing.
- CPU first; GPU and distributed execution only after a semantic and performance case is demonstrated.

**Acceptance:** each library has independent mathematical specifications, reusable tests, and a clear proof/evidence boundary. Research-specific theorems remain in their source repositories until a pinned import or a new proof is established.
