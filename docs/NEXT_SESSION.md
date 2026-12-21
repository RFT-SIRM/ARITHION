# Arithion — continuation handoff

Start every session by reading the live default branch, this file, the active feature branch, and the latest Actions run. Keep sequential work on one active feature branch until its verification and review are complete; do not create parallel branches for dependent proof work.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Verified base for the current Lean formalization: `419581373eaae04a70ecbdddfcca0d05e7600d46`.
- Active branch: `research/lean-q-equality-v0.1`.
- The branch is intentionally separate; do not merge it until its Lean build is green and the proof boundary has been reviewed.

## Implemented mathematical core

Exact Q and Q(i); finite indices; vectors, matrices, block matrices and matrix-backed linear maps; typed core terms; recursive tensor factor trees and tensor maps; associator, symmetry, distinguished tensor unit and unitors.

Tensor coherence checks are FINITE_TESTED, not universal formal proofs. Q and Q(i) field-law profiles remain ASSUMED. The exact arithmetic and typed runtime are executable reference implementations, not a completed programming language or production compiler.

## Serialization and proof objects

- Canonical core-data serialization v1 is specified in `spec/serialization-v1.md`.
- Canonical proof-object v1 is separately specified in `spec/proof-object-v1.md`.
- Both preserve canonical rational decimal strings; the formats remain separate.
- Integer components are bounded to 4096 decimal digits. Parsing and formatting use bounded decimal chunks and do not depend on CPython's process-wide integer-string conversion setting.
- SHA-256 in proof objects detects content changes but is not a signature and does not establish truth.

## Python Q-equality checkers

The designated kernel v0.1 accepts only closed rational equalities and seven constructors: reflexivity, symmetry, transitivity, additive congruence, multiplicative congruence, negation congruence, and exact normalization.

The primary checker uses integer-pair arithmetic. The independent audit verifier imports neither the primary kernel nor its proof-object codec; it uses a separate parser, tuple syntax, and `fractions.Fraction`. Their differential conformance suite covers all seven constructors, a deterministic corpus of 160 rational expressions, reconstructed syntax trees, and a shared negative corpus.

Both Python implementations remain executable software in the trusted computing base. Passing differential tests is not formal verification of either implementation.

## Active Lean formalization

- Toolchain: `leanprover/lean4:v4.33.1`.
- Lake project: root `lakefile.toml`, source directory `formalization/`.
- Core module: `formalization/Arithion/QEquality.lean`.
- Specification: `spec/proof-kernel-lean-v0.1.md`.
- The module models the exact closed expression syntax, the seven indexed derivation constructors, the exact normalization check, and an inductive theorem that every derivation preserves rational denotation.
- It uses Lean's core `Rat` type and introduces no Mathlib dependency.
- The CI workflow has a single Actions run with separate Python and Lean jobs. Check the live run for the exact branch head before treating this formalization as verified.
- The current working environment has no local `lean` or `lake` executable and cannot resolve GitHub DNS; do not claim a local Lean build. The GitHub Actions Lean job is the required compiler check.

## Verification discipline

- Inspect the live branch, commit graph, and latest CI before changing code.
- Run one CI for one coherent implementation commit. Read the actual test count, compilation result, every Python example, and the Lean build result before moving on.
- Do not create follow-up commits while that CI run is unresolved.
- Keep evidence labels explicit. Passing finite tests is not FORMALLY-PROVED.
- Do not modify upstream research repositories as part of Arithion work.

## Next step after the current CI

If the Lean build passes, review the generated theorem's axiom dependencies and add a small refinement bridge that relates the Python normal-form certificate fields to the Lean `normalizesTo` predicate. Do not claim the Python implementation is formally verified until that bridge and its implementation correspondence are actually established.
