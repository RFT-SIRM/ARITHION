# Arithion — continuation handoff

Read the live default branch, this file, the active branch, and the latest Actions run before changing anything.

## Canonical state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Default branch HEAD: `419581373eaae04a70ecbdddfcca0d05e7600d46`.
- Active branch: `research/lean-q-equality-v0.1`.
- Verified source revision: `7cc325e447aa309e6e774af6d746259bea67d0a1`.
- The source revision includes the Lean pair-correspondence fix, parser node-budget regression, and updated handoff/roadmap.
- Successful CI for that exact revision: `50901935122`.
- Public provenance record: `spec/provenance/q-equality-v0.1-2026-12-22.json`; it lists the exact source blobs, CI run, toolchains, commands, outcomes, and axiom dependencies. It is unsigned and must not be described as a cryptographic signature.

## Verified Lean correspondence

- Toolchain: `leanprover/lean4:v4.33.1`; Lean core only, no Mathlib dependency.
- Semantic model: `formalization/Arithion/QEquality.lean`.
- Canonical rational-pair representation: `formalization/Arithion/QEquality/CanonicalRational.lean`.
- Pair-operation correspondence: `formalization/Arithion/QEquality/PairRefinement.lean`.
- The following theorems compile: `addPair_toRat`, `multiplyPair_toRat`, `negatePair_toRat`, and `evalPairExpr_toExpr`.
- CI `50901935122`: Python job PASS (207 tests, compileall, and all seven exact examples); Lean job PASS (`lake build Arithion` and explicit axiom audit).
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

## Next step

M3 is complete at the documented evidence boundary. The next milestone is M2, but the source-language review found that the core is not yet ready for module/function syntax:

- `terms.py` defines a closed sum of `Const` and operation nodes; it has no variable or local-binding term.
- `infer(term)` and `evaluate(term)` take no typing/runtime environment, so open terms cannot be checked or evaluated.
- `types.py` has no function type; there are no lambda or function-application nodes.
- `serialization.py` uses a strict allow-list for v1 term tags and rejects unknown nodes; new binding nodes require an explicit compatibility/versioning decision.

Do not add a parser for declarations against an IR with no binding semantics. First specify identifier identity, lexical scope, shadowing, typing/evaluation environments, and failure behavior for unresolved names. Then decide function semantics and the v1 serialization compatibility boundary. Only after those contracts are precise should the next code change add variable/local-binding nodes and tests. The proof language remains limited to closed Q equalities.
