# Arithion — continuation handoff

Read the live default branch, this file, the active branch, and the latest Actions run before changing anything.

## Canonical state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Active branch: `research/lean-q-equality-v0.1`.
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

## Next step

Audit the exact axiom dependencies. Then add a formal bridge for Python's canonical rational pair representation (signed numerator, positive denominator, reduced gcd) into Lean's `Rat`. Prove that the certificate's numerator/denominator pair denotes the rational normal form tested by the Lean predicate. Keep the distinction explicit: this representation bridge is not yet a proof that CPython's arithmetic implementation or parser refines it.
