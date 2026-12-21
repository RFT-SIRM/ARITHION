# Arithion — continuation handoff

Read the live default branch, this file, the active branch, and the latest Actions run before changing anything.

## Canonical state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Default branch HEAD: `419581373eaae04a70ecbdddfcca0d05e7600d46`.
- Active branch: `research/lean-q-equality-v0.1`.
- Verified source revision: `3c81436d1f123c985b67bd0f82ccf46ca2f1de2c`.
- Function implementation commit: `2efe7adea6c5a2ef2fb4ce9d676e09daafcc9052`.
- Runtime closure-boundary hardening commit: `3c81436d1f123c985b67bd0f82ccf46ca2f1de2c`.
- Successful CI for that exact revision: `50912339678`.
- Public provenance record: `spec/provenance/q-equality-v0.1-2026-12-22.json`; it lists the exact source blobs, CI run, toolchains, commands, outcomes, and axiom dependencies. It is unsigned and must not be described as a cryptographic signature.

## Verified Lean correspondence

- Toolchain: `leanprover/lean4:v4.33.1`; Lean core only, no Mathlib dependency.
- Semantic model: `formalization/Arithion/QEquality.lean`.
- Canonical rational-pair representation: `formalization/Arithion/QEquality/CanonicalRational.lean`.
- Pair-operation correspondence: `formalization/Arithion/QEquality/PairRefinement.lean`.
- The following theorems compile: `addPair_toRat`, `multiplyPair_toRat`, `negatePair_toRat`, and `evalPairExpr_toExpr`.
- CI `50912339678`: Python job PASS (239 tests, compileall, and all seven exact examples); Lean job PASS (`lake build Arithion` and explicit axiom audit).
- Axiom audit output:
  - `normalizesTo_sound`, `sound`, `canonical_normalization_sound`, `addPair_toRat`, `multiplyPair_toRat`, and `evalPairExpr_toExpr` depend on `[propext, Classical.choice, Quot.sound]`.
  - `negatePair_toRat` has no axiom dependencies.
- These dependencies are recorded facts, not an axiom-free claim.

## Arithmetic and parser review

- The primary Q-equality checker uses bounded canonical integer pairs; the independent verifier imports neither the primary checker nor its proof-object codec and uses `fractions.Fraction`.
- Both proof-object readers independently enforce canonical UTF-8 JSON, duplicate-key rejection, the fixed format/version/kernel identifier, SHA-256 integrity, exact allow-listed tags and fields, positive reduced rational values, and resource limits.
- Current wire/resource limits: 2 MiB document size, 4096 decimal digits per rational component, depth 96, and 20,000 visited nodes.
- The conformance suite covers all seven proof constructors, deterministic Fraction comparisons, malformed JSON and Unicode, false certificates with recomputed digests, statement mismatch, invalid transitivity, unknown tags/fields, oversized arithmetic results, depth overflow, and process integer-string-limit independence.
- A targeted regression constructs a valid canonical document of less than 2 MiB with depth-12 expression trees whose combined decoded nodes exceed 20,000; both readers reject it for the node budget.
- The parser/arithmetic review found no implementation defect requiring a production-code change. The missing total-node-budget test was the concrete coverage gap and is now covered.
- This review is executable regression and code review evidence. It is not a formal proof of Python source refinement or a proof of the Python runtime.

## Trust boundary

- The Lean development proves the mathematical correspondence of the specified pair formulas to Lean `Rat`.
- It does not yet prove that the Python source, JSON parser, integer operations, or configured bounds refine the Lean development.
- The Python primary checker and independent verifier therefore remain executable implementations in the trusted/audit boundary.
- SHA-256 detects corruption when the digest is not replaced; it is not a signature or author attestation.
- Tensor coherence remains `FINITE_TESTED`; algebraic laws for Q and Q(i) remain `ASSUMED`.

## Verification discipline

Use this single active branch for dependent proof-kernel work. Do not create another branch. Keep the default branch untouched. Make one logically coherent commit, check its exact diff before moving the branch, then inspect both CI jobs and the theorem axiom output. Do not add another commit while CI is unresolved.

## Current implementation status

The M2 function core is implemented and CI-verified on the active branch.

- Verified HEAD: `3c81436d1f123c985b67bd0f82ccf46ca2f1de2c`.
- Function implementation: `2efe7adea6c5a2ef2fb4ce9d676e09daafcc9052`.
- Closure runtime-boundary hardening: `3c81436d1f123c985b67bd0f82ccf46ca2f1de2c`.
- Successful CI: `50912339678` — [Actions run](https://github.com/RFT-SIRM/ARITHION/actions/runs/50912339678).
- Python: 239 tests passed; `compileall` passed; all seven exact examples passed.
- Lean: `lake build Arithion` passed; explicit axiom audit passed.
- Function core: structural `FunctionType`; `Lambda`; `ApplyFunction`; exact type checking; left-to-right call-by-value application; immutable closures capturing exactly the free variables excluding the parameter; non-recursive `Let`; function extensional equality rejected.
- Runtime closure validation checks the body is a term, capture names are sorted and unique, no parameter is captured, the capture set exactly equals the free variables, each captured value inhabits its declared type, and the body infers to the declared codomain.
- Serialization: function types use type-only v2; functions use term-only v3; v1/v2 terms remain compatible. Runtime closures and their captured environments are not serializable.
- The function core is Python-implemented and CI-tested. It is **not** part of the Lean Q-equality formalization. Lean continues to formalize the separate closed rational-equality fragment and its rational-pair correspondence.

A public content-addressed provenance record is stored at `spec/provenance/function-core-v0.1-2026-12-22.json`. It records the exact source revision, Git blob identifiers, CI run, commands, results, and axiom audit. It is unsigned and is not an author signature or a proof that Python refines Lean.

## Next milestone: declarations, modules, and source elaboration

Do not expand the term algebra ad hoc. Specify and implement the declaration layer in this order:

1. Define a compilation unit and declaration namespace. Decide whether top-level values and functions share one namespace; use explicit duplicate-declaration errors.
2. Define imports as explicit module paths with deterministic resolution. Reject cycles in the first implementation; do not add filesystem search-path magic.
3. Define source spans and structured diagnostics. Errors must identify unresolved names, duplicate declarations, invalid type annotations, and type mismatches without depending on Python exception text.
4. Choose a minimal grammar for module headers, imports, type declarations, and value/function declarations. Keep expressions mapped directly to the existing typed IR.
5. Elaborate every declaration to typed IR, construct an immutable module environment, resolve imports, and re-run `infer` before any evaluation.
6. Add parser round-trip/negative tests, multi-module resolution tests, duplicate and cycle diagnostics, deterministic module serialization, and end-to-end examples.

Keep recursion excluded. Keep the Q-equality proof language closed and unchanged. Do not claim the function core is Lean-proved. The default branch must remain untouched until the user decides to merge.
