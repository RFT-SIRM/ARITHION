# Arithion — continuation handoff

Start from the live default branch and this file. Verify the latest Actions run before changing source.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`; always inspect the live ref and latest Actions run instead of treating a SHA in this file as current.
- Last source-resolver integration: PR [#4](https://github.com/RFT-SIRM/ARITHION/pull/4), squash merge `5609fde2e6bb6c9b8ea83354498250a5e55a9831`.
- The active next-stage branch is `research/visible-global-uniqueness-v0.1`, based on verified default snapshot `c72bc97a6dae448879fc645d852708bfdcbcdbf6`.
- Base snapshot CI: [51037707432](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037707432) — both `core` and `lean` passed. It ran 312 Python unit tests, `compileall`, all nine examples, `lake build Arithion`, both v2 fixtures, 25 negative decoder cases, and the axiom audit.
- No open pull requests were present when the next-stage branch was created. Retain the previous feature branch and historical branches for traceability; do not rewrite their history as part of the next task.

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

The last verified default-branch snapshot before the visible-global uniqueness milestone was `c72bc97a6dae448879fc645d852708bfdcbcdbf6`; Actions [51037707432](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037707432) passed both jobs:

- Python: 312 unit tests, `compileall`, and all nine exact examples.
- Lean: all nine build targets, the fixed one-module and generated three-module v2 fixtures, fourteen single-module rejection cases, eleven multi-module rejection cases, and `formalization/Arithion/AxiomAudit.lean`.

Use the successful run as base-state evidence only. The visible-global uniqueness branch must compile and pass its own CI before merge. Axiom output is theorem-specific; the complete development is not axiom-free.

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

## Source resolver-order certificate v2 — verified milestone

PR [#4](https://github.com/RFT-SIRM/ARITHION/pull/4) merged the v2 certificate exporter, bounded Lean decoder, and source-name resolution model.

- Merge commit: `5609fde2e6bb6c9b8ea83354498250a5e55a9831`.
- The clean PR head was `4902264a84e23886170147f94f8559878d7a0ffa`; its push and pull-request CI passed.
- Post-merge CI [51037330872](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037330872) passed on the merge commit.
- The subsequent handoff refresh [51037707432](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037707432) also passed on the then-current default snapshot.

Formal results already included:

- `NearestLexicalBinding`, `nearestLexicalName_sound`, and `nearestLexicalName_complete` specify and prove nearest lexical lookup.
- `SourceNameResolution`, `resolveSourceName_sound`, and `resolveSourceName_complete` specify and prove the abstract nearest-binder-or-unique-global rule.
- `sourceNameIdMatches_sound` and `sourceNameIdMatches_complete` connect the accepted numeric ID to that relation.
- `mem_visibleGlobalEntries_iff` and the kind, spelling, and module projection theorems characterize the executable visible-global filter.
- Before the current branch, the remaining cardinality obligation was to derive at-most-one visible global candidate from accepted name-table and namespace invariants. The current branch is dedicated to closing that proof.

The Python parser, module resolver, namespace builder, and certificate exporter are not yet proved to construct the spelling and candidate-ID environment faithfully from original source text. The root `run` expression is outside the certificate. Source-text fidelity and source-to-core denotational preservation remain separate obligations.

## Next milestone: prove parser/exporter correspondence

1. Relate the Python compiler's module graph, direct-import namespace, and name allocation to the decoded Lean name-table and module records.
2. Prove that exported source spellings and lexical binder paths correspond to the source AST and the compiler's actual resolver decisions.
3. Connect the parser/compiler output to the Lean source typing model without conflating type preservation with source-text fidelity.
4. Prove source-to-core denotational preservation, including the root `run` expression. Until these bridges are closed, the full Python elaborator remains outside the Lean proof boundary.

## Change discipline

Use one branch for one coherent change. Inspect the exact diff, perform local checks, then run one CI on the exact candidate revision. Do not start another commit while that CI is unresolved. Do not overstate Python implementation or regression tests as Lean proofs.
