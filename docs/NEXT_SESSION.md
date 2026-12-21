# Arithion — continuation handoff

Read the live default branch, this file, the active branch, and the latest Actions run before changing anything.

## Canonical state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Active branch: `research/lean-q-equality-v0.1`.
- Previous CI `50893770108` compiled both Lean modules but its axiom-audit step could not see `canonical_normalization_sound`; the audit file omitted the direct `CanonicalRational` module import. This commit fixes that import.
- CI `50894153462` confirmed the module import fix was necessary but exposed a second naming issue: `canonical_normalization_sound` is declared directly in namespace `Arithion.QEquality`, not nested in `Arithion.QEquality.CanonicalRational`. The axiom-audit reference is corrected accordingly.
- Base revision: `419581373eaae04a70ecbdddfcca0d05e7600d46`.
- Lean soundness model commit: `4db7f67442ae1dd089f00ea7751036f5e6743d45`.
- Reproducible Lake manifest commit: `07f5c7830a2fd0e4d4a111e44be539339ddceab7`.
- Successful CI on the current Lean model: `50892714264`; Python suite 194/194, source/examples compile, all seven examples pass, Lean 4.33.1 builds the formalization.

## Implemented foundation

The Python core includes exact Q and Q(i), finite indices, vectors, matrices, block matrices, linear maps, typed core terms, recursive tensor trees/maps, associator, symmetry, tensor unit and unitors.

Tensor coherence is FINITE_TESTED, not a universal proof. Algebraic laws for Q and Q(i) remain ASSUMED. Core serialization v1 and proof-object v1 are separate canonical formats. Their integer components are bounded and use decimal chunk conversion independent of CPython's process-wide integer-string limit.

The designated Python Q-equality kernel v0.1 has seven constructors: reflexivity, symmetry, transitivity, additive congruence, multiplicative congruence, negation congruence, and exact normalization. A separate verifier uses a different parser and `fractions.Fraction`. Differential tests compare seven constructors, 160 deterministic rational equalities, syntax trees, and malformed documents. Both Python checkers remain in the trusted computing base.

## Lean formalization

- Toolchain: `leanprover/lean4:v4.33.1`.
- Lake project uses Lean core only; no Mathlib dependency.
- Semantic model: `formalization/Arithion/QEquality.lean`.
- It defines closed rational expressions, all seven indexed derivation constructors, a decidable exact normal-form check, and an inductive soundness theorem.
- The Lean build passed in CI run `50892714264`.
- The CI configuration now also prints the axiom dependencies of `normalizesTo_sound` and `sound` from `formalization/Arithion/AxiomAudit.lean`. Inspect that output before claiming a particular axiom boundary.

## Formalization limits

The current Lean theorem proves soundness of the formal derivation relation in Lean's rational semantics. It does not yet prove that the Python implementation's integer-pair arithmetic or JSON certificate parser refines that Lean relation. Do not describe the Python checker as formally verified.

## Verification discipline

Use this single active branch for dependent Lean work. Do not create another branch for the next subtask. Make one logically coherent commit, then inspect both the Python and Lean jobs plus the axiom-audit output before continuing. Do not edit the default branch directly or create another commit while CI is unresolved.

## Current verified Lean audit and representation bridge

- CI run `50893369449` passed both jobs. Python: 194/194 tests, compile and all examples passed. Lean: build and explicit theorem-axiom audit passed.
- The axiom audit reported `[propext, Classical.choice, Quot.sound]` for `normalizesTo_sound` and `sound`. This is the observed dependency set; do not describe these theorems as axiom-free.
- `CanonicalRational` is now represented by a signed numerator, positive natural denominator, and coprimality proof. `toRat` constructs Lean's core `Rat` from exactly those fields, and `canonical_normalization_sound` connects the pair to the existing exact normalization predicate.
- This is only a mathematical representation bridge. It does not prove refinement of Python arithmetic, parsing, or JSON proof objects.

## Current correspondence milestone

- The narrow refinement specification is `spec/python-kernel-refinement-v0.1.md`.
- The focused tests are in `tests/test_proof_kernel_refinement.py`. They cover canonical pair normalization, addition, cross-cancelled multiplication, negation, four expression constructors, preserved syntax order, seeded arithmetic corpora, and 4096-digit cancellation cases.
- The checked source module is byte-identical to Git blob `2b5b2c13f0d2b19e5b70e09cc7bb3d7db2b1dafb` at the previously verified baseline.
- The isolated sandbox audit ran 33 focused tests and compile checks successfully; an additional 10,000-pair differential run checked add, multiply, and negate against `fractions.Fraction`.
- This remains finite regression evidence. It is not a formal refinement proof of the Python implementation. Read the latest CI for the exact current branch head before continuing.

## Next step

Formalize the pair-operation correspondence in Lean: prove semantic preservation for the gcd-reduced addition formula, cross-cancelled multiplication formula, negation, and recursive expression mapping. Use the current canonical pair bridge and core `Rat`; do not expand the expression language or introduce unrelated dependencies. Keep the Python source and parser inside the stated trusted boundary until an actual implementation-refinement proof exists.
