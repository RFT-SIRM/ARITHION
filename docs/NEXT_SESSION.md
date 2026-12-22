# Arithion — continuation handoff

Start from the live default branch and this file. Verify the latest Actions run before changing source.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Source/compiler integration baseline: `3198bc90d7d8298245bfec9d939234ff4803ad4b`.
- Current default HEAD: `5609fde2e6bb6c9b8ea83354498250a5e55a9831`.
- Source-resolver PR [#4](https://github.com/RFT-SIRM/ARITHION/pull/4) merged by squash on 2026-12-22 into `Основной`.
- PR head retained as the clean one-commit snapshot `4902264a84e23886170147f94f8559878d7a0ffa` on `research/source-type-preservation-v0.1` for traceability.
- Exact push CI [51036966616](https://github.com/RFT-SIRM/ARITHION/actions/runs/51036966616) and PR CI [51037161211](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037161211) passed on the PR head. Post-merge CI [51037330872](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037330872) passed on the current default HEAD.
- No open pull requests remain.
- Handoff history includes refresh commits `1f04ae85bf47a0c09cb8e23fc164365bce24a674` and `8983c38f35f8c75af0b2d2d3b5f9f2cf2d486f8b`.
- Core integration PR: [#1](https://github.com/RFT-SIRM/ARITHION/pull/1), merged by squash.
- Source parser PR: [#2](https://github.com/RFT-SIRM/ARITHION/pull/2), merged by squash.
- Module compiler PR: [#3](https://github.com/RFT-SIRM/ARITHION/pull/3), merged by squash.
- Module compiler source revision: `aa32642cd9cf4755ba52436b9e2fa2e3a916b713`.
- Module compiler push CI: [50998278587](https://github.com/RFT-SIRM/ARITHION/actions/runs/50998278587) — Python and Lean jobs passed.
- Module compiler PR CI: [50998437556](https://github.com/RFT-SIRM/ARITHION/actions/runs/50998437556) — Python and Lean jobs passed.
- Post-merge source/compiler CI: [50998586847](https://github.com/RFT-SIRM/ARITHION/actions/runs/50998586847) — Python and Lean jobs passed.
- Verified handoff refresh CI: [50998980143](https://github.com/RFT-SIRM/ARITHION/actions/runs/50998980143) — Python and Lean jobs passed on commit `8983c38f35f8c75af0b2d2d3b5f9f2cf2d486f8b`.
- Parser/compiler research branches are retained for traceability. Historical branches should not be deleted without checking their unique content.
- PR #4 is merged. Do not reopen or duplicate it; continue with the open proof obligations below.

## Included implementation

The merged tree includes canonical core serialization, the bounded Q-equality proof kernel, proof-object v1, an independent Fraction-based verifier, verifier conformance and resource-bound tests, Lean 4 formalization of the closed Q-equality derivation relation, canonical rational-pair correspondence, typed lexical bindings, and the first-class non-recursive function core.

Function core details:
- Structural `FunctionType`, `Lambda`, and `ApplyFunction`.
- Exact domain/codomain checking and left-to-right call-by-value application.
- Immutable closures capturing exactly the free variables excluding the parameter.
- Non-recursive `Let`; function extensional equality rejected.
- Type-only serialization v2 and function-term serialization v3; older formats retained.
- Runtime closure validation checks the term body, exact capture set, captured value types, and inferred codomain.
- Runtime closures are not serializable.

The function core is implemented and tested in Python. It is not part of the Lean Q-equality formalization. Do not describe the Python frontend/runtime as Lean-proved.

## Verification evidence

The latest verified post-merge workflow [50998586847](https://github.com/RFT-SIRM/ARITHION/actions/runs/50998586847) ran on exact default HEAD `3198bc90d7d8298245bfec9d939234ff4803ad4b` and completed successfully:
- Python: 299 unit tests passed.
- `compileall`: passed.
- All nine exact examples passed, including the two-module source compile-and-execute example.
- `lake build Arithion`: passed.
- `formalization/Arithion/AxiomAudit.lean`: passed.

The axiom audit continues to report `[propext, Classical.choice, Quot.sound]` for `normalizesTo_sound`, `sound`, `canonical_normalization_sound`, `addPair_toRat`, `multiplyPair_toRat`, and `evalPairExpr_toExpr`. `negatePair_toRat` has no reported axiom dependencies. Do not call the full development axiom-free.

The unsigned provenance records remain:
- `spec/provenance/q-equality-v0.1-2026-12-22.json`
- `spec/provenance/function-core-v0.1-2026-12-22.json`

They identify source revisions, blob hashes, CI runs, commands, outcomes, and the stated trust boundary. They are not signatures or proof of Python-to-Lean refinement.

## Trust boundary

Lean formalizes the closed Q-equality semantics and selected rational-pair operation correspondences. It does not prove the Python source, JSON parser, typed IR, function closures, or general evaluator. Tensor coherence remains finite-tested; algebraic law profiles retain their stated evidence status.

## Source language v0.1 — parser, resolver, and typed lowering merged

The parser/AST was integrated by PR #2. The deterministic module compiler and typed source lowering were integrated by PR #3; squash merge `3198bc90d7d8298245bfec9d939234ff4803ad4b`.

The parser supports module headers, dotted imports, top-level value/function declarations, optional final `run`, types `Rat`, `GaussianRat`, `Bool`, nested `Fn(domain,codomain)`, exact rational literals, booleans, names, arithmetic, equality, one-argument calls, lambdas, and non-recursive local `let`.

The module compiler:
- accepts an explicit mapping of module paths to source strings; it performs no filesystem lookup;
- compiles only modules reachable from the root module;
- exposes declarations from directly imported modules only; no transitive re-export;
- rejects missing modules, module-name mismatches, duplicate imports, import cycles, imported-module `run`, ambiguous imported names, and local/import shadowing;
- allows forward declarations only when the dependency graph is acyclic;
- rejects recursive declaration dependencies;
- generates deterministic internal binding names checked against source identifiers;
- lowers only to existing typed core constructors, including `Var`, `Let`, `Lambda`, `ApplyFunction`, `Add`, `Mul`, and `Equal`;
- checks every declaration annotation, the root expression, and the final lowered term with `infer`;
- rechecks the recorded `CompiledProgram.result_type` before evaluation.

Resource bounds include 128 reachable modules, 4,096 source-map entries, 8,000,000 reachable source characters, 256 top-level declarations, and expression AST depth 128. The AST-depth guard also catches long left-associative chains.

Regression coverage: 29 parser tests and 31 resolver/elaboration tests are included in the 299-test project suite. The CI runs `examples/module_execution.py`, which compiles and executes a two-module program exactly.

This frontend is implemented in Python. The Lean Q-equality development does not prove parsing, module resolution, elaboration, or source-to-IR preservation. No compiled source program is `KERNEL-CHECKED` solely because it compiles.

## Source-to-core typing preservation — partial formal milestone

Feature branch: `research/source-type-preservation-v0.1`.

- Expression theorem: `Arithion.SourcePreservation.lower_preserves_typing`.
- Context-transfer theorem: `Arithion.SourcePreservation.sourceTyping_context_congr`, based on binder-aware free-name judgments in `SourceUses`.
- Ordered-declaration contract: `Arithion.SourcePreservation.SourceDeclarationsOrdered`. It requires fresh declaration identifiers, every free dependency to be present in the earlier context, and initializer typing in the completed context.
- Derived results: `ordered_context_included` proves context inclusion from the recursive order; `ordered_declarations_are_typed` derives the prefix-typed list; `ordered_declarations_final_context` identifies the completed context with sequential extension.
- Lowering result: `lower_ordered_declarations_preserves_typing` proves typing preservation for the ordered list lowered into nested non-recursive lets.
- Axiom audit: the source-preservation theorems depend only on `propext`; `ordered_declarations_final_context` has no axiomatic dependencies. The existing Q-equality axioms are unchanged.
- Resolver regressions: 301 project unit tests pass. Two added cases cover a diamond-shaped module/declaration dependency graph and stable output under reordered declaration input.
- Exact verified revision: `abad32e19cdaf8576282aee0020311ae1d894788`.
- Exact Actions run: [51008297535](https://github.com/RFT-SIRM/ARITHION/actions/runs/51008297535) — success; 301 Python tests, compileall, nine examples, `lake build Arithion`, and axiom audit.

This is a theorem about the formal Lean model and its explicit ordering premises. It does not establish that the Python resolver or Kahn-style sorter constructs a proof of `SourceDeclarationsOrdered`. Parsing, graph construction, direct-import namespace construction, identifier allocation, actual module/declaration ordering, runtime evaluation, and denotational equivalence remain outside the formal proof. Source programs are not `KERNEL-CHECKED` merely because they compile.

## Source resolver-order certificate v2 — merged milestone

- PR [#4](https://github.com/RFT-SIRM/ARITHION/pull/4) is merged into `Основной` by squash.
- Merge commit: `5609fde2e6bb6c9b8ea83354498250a5e55a9831`.
- PR head retained as a clean one-commit snapshot: `4902264a84e23886170147f94f8559878d7a0ffa`.
- Post-merge Actions [51037330872](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037330872) passed both `core` and `lean` jobs on the exact merge commit.

Implementation and evidence:

- Deterministic resolver-order certificate v2 adds source spellings to variable uses and lexical binder records. The historical v1 specification is retained; its unused v1 fixture file is not carried into the merged tree.
- The bounded Lean decoder checks canonical name-table IDs/keys, direct-import visibility, lexical binder paths, namespace collisions, spelling-to-ID agreement, canonical JSON/rationals, module/dependency order, and exact declared/ordered records.
- The abstract nearest-binder and source-name resolver soundness/completeness theorems are proved. The decoder uses the same executable resolver.
- The executable visible-global filter has a membership equivalence and projections for global kind, exact declaration spelling, and current/direct-import module visibility.
- Push and pull-request verification on the exact PR head passed: 312 Python unit tests, `compileall`, nine examples, nine Lean build targets, both v2 fixtures, 14 single-module rejection cases, 11 multi-module rejection cases, and AxiomAudit. The post-merge run passed as well.
- Six abstract resolver theorems have axiom dependency `propext` only. The four visible-global membership/projection theorems also depend on `Classical.choice` and `Quot.sound`. Existing Q-equality and resolver-order theorem dependencies remain separately recorded; the development is not axiom-free.

Trust boundary:

The decoder's candidate filter is characterized, but the at-most-one theorem from accepted name-table and namespace invariants remains open. The Python parser, namespace builder, and exporter are not yet proved to construct the spelling and candidate-ID environment faithfully from original source text. The root `run` expression and source-to-core denotational preservation also remain open. Do not describe the complete elaborator as proof-checked.

## Next milestone: close the source-to-certificate bridge

1. Prove that accepted global-key and namespace checks imply at most one matching visible global entry; keep the proof separate from executable ambiguity rejection.
2. Relate the decoded module/import environment and name table to the source compiler's namespace construction.
3. Prove that Python parsing and certificate export preserve each identifier spelling and its resolved global/binder ID.
4. Then prove source-to-core denotational preservation, including the root `run` expression. Until then, retain the explicit trust boundary and do not call the full elaborator proof-checked.

## Change discipline

Use one branch for one coherent change. Inspect the exact diff, perform local checks, then run one CI on the exact candidate revision. Do not start another commit while that CI is unresolved. Do not overstate Python implementation or regression tests as Lean proofs.
