# Arithion — continuation handoff

Start from the live default branch and this file. Verify the latest Actions run before changing source.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`; inspect the live ref and latest Actions run before changing source.
- Current verified source baseline: `5bdc68be222a7f95af159a1ce50b859e7a648698`.
- PR [#14](https://github.com/RFT-SIRM/ARITHION/pull/14) added proof-carrying source declaration typing to the v2 resolver decoder.
- PR #14 squash merge: `5bdc68be222a7f95af159a1ce50b859e7a648698`.
- Post-merge CI [51075545802](https://github.com/RFT-SIRM/ARITHION/actions/runs/51075545802) passed both jobs on this exact HEAD.
- PR [#13](https://github.com/RFT-SIRM/ARITHION/pull/13) remains the four-module transitive-import and expanded expression-AST correspondence milestone.
- Merged resolver milestones: PRs #4–#14; see README, roadmap, and v2 specification for exact proof results and trust boundaries.
- No open PRs. The merged feature branch is retained for traceability; start any new work from the live default ref.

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

Latest post-merge CI: Actions [51075545802](https://github.com/RFT-SIRM/ARITHION/actions/runs/51075545802), successful on exact default HEAD `5bdc68be222a7f95af159a1ce50b859e7a648698`.

- Python: 316 unit tests, `compileall`, and all nine exact examples.
- The independent source-AST/certificate oracle test passed.
- Lean: all nine build targets; fixed one-module, existing three-module, and expanded four-module certificates decoded and passed the typed declaration checker, preserving exact path/ID occurrence evidence.
- Fixture occurrence counts: 1 (fixed), 11 (existing multi-module), and 38 (expanded four-module corpus).
- The typed-decoder regression rejects a certificate whose declaration type is changed from Rat to Bool while the resolver-only v2 API still accepts that structurally valid mutation.
- Lean also rejected fourteen single-module and eleven multi-module structural malformed variants.
- AxiomAudit: `sourceExpressionTypingCheck_sound` and `checkSourceDeclarationsTyped_sound` depend on `propext`; `validModuleDeclarationTyping_sound` depends on `propext`, `Classical.choice`, and `Quot.sound`.

## Trust boundary

Lean formalizes the closed Q-equality semantics and selected rational-pair operation correspondences. The v2 typed-decoder entry point additionally checks all decoded module declaration initializers and returns both source-typing and variable-occurrence correspondence evidence. It does not prove Python source parsing/export, the root `run` expression omitted from v2, the Python typed IR, function closures, or the general evaluator. Tensor coherence remains finite-tested; algebraic law profiles retain their stated evidence status.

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

Regression coverage: the project suite now contains 316 unit tests. The independent source-AST/certificate regression covers the complete bounded serialized expression grammar, source type forms, four-module transitive imports, direct-import-only visibility, precedence/associativity, nested calls, and repeated-name binder identity. The CI runs `examples/module_execution.py`, which compiles and executes a two-module program exactly.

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

## Source resolver-order certificate v2 — verified milestones

PR [#4](https://github.com/RFT-SIRM/ARITHION/pull/4) merged the v2 certificate exporter, bounded Lean decoder, and source-name resolution model.

- Merge commit: `5609fde2e6bb6c9b8ea83354498250a5e55a9831`.
- Post-merge Actions [51037330872](https://github.com/RFT-SIRM/ARITHION/actions/runs/51037330872) passed on that commit.

PR [#5](https://github.com/RFT-SIRM/ARITHION/pull/5) proved visible-global uniqueness from accepted name-table and namespace invariants.

- Merge commit: `5fc17007637d5255bdc6d1796a8a09aedad5d50d`.
- Post-merge Actions [51040116935](https://github.com/RFT-SIRM/ARITHION/actions/runs/51040116935) passed both jobs on that HEAD.
- `validNameTable_globalKeys_nodup` and `visibleGlobalEntries_atMostOne` are included in AxiomAudit. Their transitive dependencies are `propext`, `Classical.choice`, and `Quot.sound`.

PR [#6](https://github.com/RFT-SIRM/ARITHION/pull/6) proved the direct-import external-name projection.

- Merge commit: `2752f56d24a18cb1f823bcee9b7771bb9002015e`.
- Post-merge Actions [51041676158](https://github.com/RFT-SIRM/ARITHION/actions/runs/51041676158) passed both jobs.
- `expectedDirectImportIds` and `validModuleRecords_directImportProjection` express and prove exact direct-import external-name order.

PR [#13](https://github.com/RFT-SIRM/ARITHION/pull/13) expanded the independent Python-AST/certificate corpus across transitive imports and expression shapes.

- Merge commit: `78e87fe8fc102731a256a423019420bebb54b475`.
- Post-merge Actions [51065419020](https://github.com/RFT-SIRM/ARITHION/actions/runs/51065419020) passed both jobs.
- The source graph has four reachable modules: `app.main` directly imports `extra.gauss` and `arith.base`; `extra.gauss` directly imports `deep.base`.
- The independent namespace oracle verifies `deepValue` is visible inside `extra.gauss` but is not re-exported into `app.main`; `inherited` is a direct export of `extra.gauss` and is visible in the root.
- Explicit AST assertions cover left-associative addition, multiplication precedence, parentheses, nested calls, nested lambda/local-let shadowing, lambda-in-let, and boolean equality nesting.
- Repeated `x` binders at different lambda and local-let structural paths retain distinct canonical IDs, with name-table order checked by path.
- No production parser, compiler, or exporter code changed; the oracle remains independent of production private helpers.
- The rich four-module certificate carries 38 variable occurrences. Lean decodes it and checks exact ordered path/ID correspondence for every occurrence.
- This is finite cross-implementation regression evidence, not a universal parser-refinement proof.

PR [#14](https://github.com/RFT-SIRM/ARITHION/pull/14) added a proof-carrying source declaration type checker to the resolver-order v2 decoder.

- Squash merge commit: `5bdc68be222a7f95af159a1ce50b859e7a648698`.
- Push CI [51075106608](https://github.com/RFT-SIRM/ARITHION/actions/runs/51075106608), PR CI [51075367274](https://github.com/RFT-SIRM/ARITHION/actions/runs/51075367274), and post-merge CI [51075545802](https://github.com/RFT-SIRM/ARITHION/actions/runs/51075545802) passed both jobs.
- `inferSourceTypeWithEvidence` performs syntax-directed inference and returns an `InferredSourceTyping` structure containing the inferred `SourceType` and a `SourceHasType` derivation.
- `checkSourceDeclarationsTyped` checks initializer annotations in certified dependency order. A module's initial context contains only its validated direct-import global IDs; each local declaration is inserted only after its initializer passes.
- `sourceExpressionTypingCheck_sound` and `checkSourceDeclarationsTyped_sound` derive the declarative typing judgments from successful executable checks.
- `validModuleDeclarationTyping_sound` packages the proof for every decoded module. `decodeTypedResolverOrderDocumentWithEvidence` returns `TypedDecodedDocument`, preserving both the base decoder's variable-occurrence path/ID evidence and the module declaration-typing evidence.
- The fixed one-module, generated three-module, and rich four-module fixtures all passed the typed decoder; the rich fixture retains 38 checked variable occurrences. A type-only negative mutation is accepted by the legacy resolver-only API and rejected by the typed API.
- AxiomAudit reports `[propext]` for `sourceExpressionTypingCheck_sound` and `checkSourceDeclarationsTyped_sound`; `validModuleDeclarationTyping_sound` reports `[propext, Classical.choice, Quot.sound]`.
- Boundary: v2 still omits the root `run` expression. This validates declarations in the decoded Lean model; it does not prove Python parser/exporter refinement or runtime/denotational preservation.

PR [#12](https://github.com/RFT-SIRM/ARITHION/pull/12) added an independent Python-AST-to-certificate oracle and a full-expression Lean fixture.

- Merge commit and current default HEAD: `833ee57d717214f9185fb6908561798a92d06c36`.
- Post-merge Actions [51060908196](https://github.com/RFT-SIRM/ARITHION/actions/runs/51060908196) passed both jobs.
- The oracle parses source modules directly and independently projects module order, direct-import namespaces, global/binder IDs and paths, spelling, types, expressions, dependency edges, and ordered declarations; it does not call exporter or compiler-private helpers.
- Coverage includes all seven expression AST classes and all four source type forms. The source map includes an unreachable module and a root `run` expression.
- The rich source map compiles to a `Rat` result. Resolver certificate v2 intentionally omits the root `run` expression.
- CI decodes the generated rich three-module certificate in Lean and confirms exact path/ID correspondence for all 20 variable occurrences.
- This is finite implementation evidence, not a universal proof of the Python lexer/parser.

PR [#11](https://github.com/RFT-SIRM/ARITHION/pull/11) completed exact correspondence between JSON variable occurrence traversal and the decoded Lean `SourceExpr` tree.

- Merge commit and current implementation HEAD: `9f18426a3bd5e2be70d701b745e85fd4f3b93b52`.
- Post-merge Actions [51056002404](https://github.com/RFT-SIRM/ARITHION/actions/runs/51056002404) passed both jobs.
- `sourceExpressionVariableKeys` independently projects variable paths/IDs from the decoded `SourceExpr` grammar.
- `decodedDocumentVariableKeys` and `resolvedVariableOccurrenceKeys` produce ordered keys `(module, declaration, path, ID)` from the decoded tree and JSON traversal respectively.
- `validateSourceNameResolution` rejects the document unless these sequences are exactly equal, including order and multiplicity.
- `ValidatedVariableOccurrences` retains the equality proof; `validatedVariableOccurrences_pathIdCorrespondence` exposes it as a reusable Lean theorem.
- `decodeResolverOrderDocumentWithEvidence` returns the dependent evidence bundle; the original document-only API and list-returning convenience API remain available.
- CI confirmed exact correspondence for the fixed one-module fixture (1 occurrence) and generated three-module fixture (11 occurrences).
- AxiomAudit reports `[propext, Classical.choice, Quot.sound]` for the equality theorem.

PR [#10](https://github.com/RFT-SIRM/ARITHION/pull/10) exposed proof-carrying source variable occurrence resolution.

- Merge commit and current default HEAD: `a06a50b6b73d5f96e30d31956876e770c13f3293`.
- Post-merge Actions [51053532211](https://github.com/RFT-SIRM/ARITHION/actions/runs/51053532211) passed both jobs.
- `ResolvedVariableOccurrence` records module, declaration, structural expression path, exact spelling, supplied numeric ID, lexical environment, visible-global IDs, and a `SourceNameResolution` proof.
- `decodeResolverOrderDocumentWithOccurrences` returns the decoded document and these records. The original `decodeResolverOrderDocument` API remains backward-compatible.
- `resolvedVariableOccurrence_resolves` proves that the recorded inputs re-resolve to the supplied numeric ID.
- Lean fixture CI retained 1 occurrence in the fixed one-module fixture and 11 in the generated three-module fixture.
- AxiomAudit reports only `[propext]` for the new theorem.
- The nested lambda/local-let Python regression covers function-parameter, let, inner lambda, and imported-global IDs under repeated spelling shadowing.

PR [#9](https://github.com/RFT-SIRM/ARITHION/pull/9) completed exact structural binder path/ID correspondence.

- Merge commit and current implementation HEAD: `8f44b27ad50f4deea366602c88fb5609010e84f1`.
- Post-merge Actions [51050649844](https://github.com/RFT-SIRM/ARITHION/actions/runs/51050649844) passed both jobs.
- `structuralBinderKeys` extracts binder path/ID sites from decoded declarations.
- `binderNameKeys` extracts the matching module/declaration/path/ID sequence from the binder name table.
- `validNameTable_binderKeyCorrespondence` proves exact membership in both directions and duplicate-free `(module, declaration, path)` sites.
- The Python regression compares the actual parser-AST binder collector against the exported binder table, including exact source spelling.
- AxiomAudit reports `[propext, Classical.choice, Quot.sound]` for the new theorem.

PR [#8](https://github.com/RFT-SIRM/ARITHION/pull/8) completed the decoded module-declaration and namespace correspondence milestone.

- Merge commit: `9cb419fb735febf6c0210730b1e75c2b8a22035e`.
- Post-merge Actions [51048173541](https://github.com/RFT-SIRM/ARITHION/actions/runs/51048173541) passed both jobs.
- `GlobalNameEntryMatches` relates each global entry to its module, declaration spelling, source spelling, and numeric declaration ID.
- `validNameTable_globalEntryCorrespondence` proves both directions: every global entry comes from a decoded declaration, and every decoded declaration has a global entry.
- `validNameTable_globalEntry_unique` proves there is exactly one such entry for each decoded declaration.
- `visibleGlobalEntries_hasDeclarationOrigin` and `moduleDeclaration_hasVisibleGlobalEntry`, together with `visibleGlobalEntries_atMostOne`, characterize the local/direct-import visible namespace.
- The Python regression exercises the actual symbol and namespace builder on the multi-module graph and checks that transitive exports are absent.
- AxiomAudit reports `[propext, Classical.choice, Quot.sound]` for all four new theorems.

PR [#7](https://github.com/RFT-SIRM/ARITHION/pull/7) completed the canonical global/binder ID allocation milestone.

- `canonicalGlobalNameIds` orders global entries by `(module path, declaration spelling)`.
- `canonicalBinderNameIds` orders binders by `(module path, declaration spelling, structural binder path)`.
- `validNameTable_canonicalIdSequences` proves that accepted tables assign the first contiguous ID range to globals and the immediately following range to binders.
- The duplicate sorting pass was removed; canonical ordering is checked through one predicate in the accepted-name-table validation path.
- The multi-module regression checks both key orders and exact global/binder ID ranges.
- AxiomAudit reports `[propext, Classical.choice, Quot.sound]` for the new theorem.

## Next milestone: universal parser refinement and program certificate boundary

1. Decide whether v2 should remain a declarations/imports certificate or whether a separately versioned source-program certificate should include the root `run` expression.
2. For universal frontend guarantees, formalize the token grammar and prove a parser implementation refines it, or introduce a verified parser; finite Python corpus tests do not prove this.
3. Relate Python module/name resolution and source-to-core lowering to their Lean models with explicit premises and outputs.
4. Keep runtime evaluator correspondence and denotational preservation separate; do not infer them from certificate consistency.

## Change discipline

Use one branch for one coherent change. Inspect the exact diff, perform local checks, then run one CI on the exact candidate revision. Do not start another commit while that CI is unresolved. Do not overstate Python implementation or regression tests as Lean proofs.
