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

M2 lexical-binding foundation is published and verified:

- Code HEAD: `86f3947468e5f3c47847f82c5e055db24114bde0`.
- Commit: [Add typed lexical variables and local bindings](https://github.com/RFT-SIRM/ARITHION/commit/86f3947468e5f3c47847f82c5e055db24114bde0).
- CI run `50905883657`: both jobs passed.
- Core job: 221 unit tests passed; `compileall` passed; all seven exact examples passed.
- Lean job: `lake build Arithion` and explicit axiom audit passed.
- Changed files: `names.py`, `environment.py`, `terms.py`, `checker.py`, `evaluator.py`, `serialization.py`, public exports, `tests/test_bindings.py`, and the two binding/serialization specifications.
- `Var` resolves via an explicit typing/runtime environment. `Let(name, value, body)` is non-recursive; the RHS uses the outer scope, the body uses a copied extended scope, shadowing is local.
- Identifiers are case-sensitive ASCII `[A-Za-z_][A-Za-z0-9_]{0,127}`.
- Binding-free terms preserve the exact v1 wire representation. Terms containing `Var`/`Let` use a strict term-only v2 envelope. Type and value documents remain v1. A v2 document without binding tags and v1 documents containing new tags are rejected. Free/open terms are not serializable without their context.
- The Lean proofs and axiom dependencies are unchanged by this Python IR extension. The new `Var`/`Let` semantics are covered by Python tests and have not yet been formalized in Lean.
- CI confirms remote execution only; this session's local container cannot reach GitHub by DNS and has no Lean/Lake binary, so no local build claim is made.

## M2 function design gate

Do not begin a parser or function implementation immediately. First decide and specify:

1. Whether functions are first-class values, and whether function types carry domain/codomain types or an explicit parameter context.
2. Whether lambdas are non-recursive closures that capture an immutable environment snapshot.
3. Whether function application evaluates the function and argument call-by-value and type-checks the parameter before entering the closure.
4. Whether recursion is excluded from v0.2 or introduced through an explicit typed recursive binding with a termination/evaluation policy.
5. How closure values are serialized. A closure with captured environment is not a closed pure term under the current v2 format; either add a precise environment-bearing v3 format or exclude function-valued terms from serialization.
6. Whether named functions/modules elaborate into lambdas or need a separate declaration-level IR.

Keep the proof language limited to closed Q-equalities. Do not extend the Lean kernel to arbitrary open terms as a side effect of adding general IR variables.
