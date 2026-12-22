# Arithion — continuation handoff

Start from the live default branch and this file. Verify the latest Actions run before changing source.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Current verified source baseline: `a5c436ea8c89710d6a6ff19e284a51f5f385a9b1`.
- PR [#20](https://github.com/RFT-SIRM/ARITHION/pull/20) added the Lean pre-resolution parser for complete source modules, expressions, and types; squash merge `a5c436ea8c89710d6a6ff19e284a51f5f385a9b1`.
- PR #20 push CI [51096478103](https://github.com/RFT-SIRM/ARITHION/actions/runs/51096478103), PR CI [51096911439](https://github.com/RFT-SIRM/ARITHION/actions/runs/51096911439), and post-merge CI [51097110241](https://github.com/RFT-SIRM/ARITHION/actions/runs/51097110241) passed on their exact candidate/merge SHAs.
- PR [#19](https://github.com/RFT-SIRM/ARITHION/pull/19) added the Lean pre-resolution expression/type parser; squash merge `e858d35b41c11cde3385fd46eefa524cfa65984a`.
- PR #19 push CI [51094432363](https://github.com/RFT-SIRM/ARITHION/actions/runs/51094432363), PR CI [51094762296](https://github.com/RFT-SIRM/ARITHION/actions/runs/51094762296), and post-merge CI [51094999308](https://github.com/RFT-SIRM/ARITHION/actions/runs/51094999308) passed on their exact candidate/merge SHAs.
- PR [#18](https://github.com/RFT-SIRM/ARITHION/pull/18) pinned and formalized the v0.1 source-lexer contract; squash merge `dd4a6d60c7c3235c3f11136bccb713ef3a433f4c`.
- PR #18 push CI [51088666015](https://github.com/RFT-SIRM/ARITHION/actions/runs/51088666015), PR CI [51088908766](https://github.com/RFT-SIRM/ARITHION/actions/runs/51088908766), and post-merge CI [51089142511](https://github.com/RFT-SIRM/ARITHION/actions/runs/51089142511) passed on the corresponding exact commits.
- PR [#17](https://github.com/RFT-SIRM/ARITHION/pull/17) added Lean big-step operational semantics and the source-to-core evaluation-simulation theorem.
- PR #17 squash merge: `aaac6ba0d0d6244d4d1878e14c0d45602bb4e770`; post-merge CI [51085070996](https://github.com/RFT-SIRM/ARITHION/actions/runs/51085070996) passed on this exact HEAD.
- PR [#16](https://github.com/RFT-SIRM/ARITHION/pull/16) added flattened-program typing evidence; squash merge `751e8e0c297931711da08ec2df51b536a3d51de1`.
- PR [#15](https://github.com/RFT-SIRM/ARITHION/pull/15) added the source-program certificate v1 root-`run` envelope; squash merge `d3305c6133dbad6847ef79d275b9c4b431036dc4`.
- PR [#14](https://github.com/RFT-SIRM/ARITHION/pull/14) added proof-carrying source declaration typing to resolver v2; squash merge `5bdc68be222a7f95af159a1ce50b859e7a648698`.
- PR [#13](https://github.com/RFT-SIRM/ARITHION/pull/13) remains the four-module transitive-import and expanded expression-AST correspondence milestone.
- Merged resolver/source-formal milestones: PRs #4–#20; see README, roadmap, and specifications for exact proof results and trust boundaries.
- No open PRs. Retain merged research branches for traceability; start new work from the live default ref.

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

Latest post-merge CI: Actions [51097110241](https://github.com/RFT-SIRM/ARITHION/actions/runs/51097110241), successful on exact default HEAD `a5c436ea8c89710d6a6ff19e284a51f5f385a9b1`.

- Python: 325 unit tests, `compileall`, and all nine exact examples.
- Lean: all twelve build jobs.
- The Lean source parser matched 23 Python-generated expression AST cases, 9 source-type cases, and 26 complete module cases, including import/declaration order, module/run spans, malformed-input diagnostics, and duplicate-declaration previous spans.
- The Lean source-lexer reference matched all 10 Python-generated lexical conformance cases.
- The fixed one-module, generated three-module, and expanded four-module certificates pass the typed resolver decoder; the four-module source-program fixture includes all 25 reachable declarations, 2 root-run local binders, and 3 resolved root-run variable occurrences.
- The root-run negative fixture with a forged result type is rejected.
- AxiomAudit includes the operational theorem: `EnvironmentCorrespondence.lookup` depends on `[propext]`; `lower_preserves_evaluation` depends on `[propext, Classical.choice, Quot.sound]`.
- The source-lexer module builds without new linter warnings or `sorry` declarations. One pre-existing non-fatal warning remains at `formalization/Arithion/ResolverCertificate.lean:566` (unused simp argument `ContextDomain`).

## Trust boundary

Lean formalizes the closed Q-equality semantics and selected rational-pair correspondences. The resolver v2 typed-decoder entry point checks every decoded module's ordered declaration initializers and retains source-typing plus variable-occurrence evidence. The separately versioned source-program v1 decoder includes the root `run`, checks its canonical binder/occurrence paths and type, types every reachable module declaration in canonical flattened order, and retains a `CoreHasType` proof for the complete nested-let lowering plus `run`.

The new `Arithion.SourceCoreEvaluation` module defines big-step semantics for the resolved source/core fragment (Rat, Gaussian rationals, Bool, lexical lookup, arithmetic, equality, lambdas, call-by-value application, and non-recursive let). `lower_preserves_evaluation` proves simulation between those two Lean semantics with structurally corresponding result values and closure environments.

`Arithion.SourceLexing` now provides a bounded Lean reference tokenizer for the v0.1 lexical rules. The Python implementation uses the same fixed 29-code-point Python 3.13 whitespace set; comments terminate only at LF or EOF; line numbers advance only at LF; offsets and columns count Unicode scalar values. CI compares the actual Python lexer against the Lean reference on a 10-case generated corpus, including all whitespace code points.

This is finite cross-implementation evidence for the tokenizer and the complete module/expression/type parser, not a proof that either implementation agrees for every possible input. The Lean parser now handles the bounded v0.1 whole-module grammar, but universal grammar correctness, Python lexer/parser refinement, Python module namespace builder, exporter, emitted core terms, and Python evaluator remain outside the formal theorem. In particular, the Lean semantic model stores whole corresponding lexical environments in closures, while the Python evaluator captures only free variables. Do not describe Python source programs or runtime execution as Lean-proved. Tensor coherence remains finite-tested; algebraic law profiles retain their stated evidence status.

## Source lexer v0.1 — fixed lexical contract and Lean reference

PR [#18](https://github.com/RFT-SIRM/ARITHION/pull/18) pinned the lexical behavior already implemented by the Python lexer and added an independently executable Lean reference.

- Merge commit: `dd4a6d60c7c3235c3f11136bccb713ef3a433f4c`.
- The language specification lists the exact 29 Python 3.13 `str.isspace()` code points; the Python lexer now uses that fixed set rather than delegating behavior to the host runtime's Unicode database.
- Line comments end only at LF or EOF. CR and U+2028/U+2029 do not terminate comments.
- Only LF advances line numbers. Offsets and columns count Unicode scalar values; tabs count as one column. Lone surrogates are rejected as outside the source alphabet.
- `Arithion.SourceLexing.lexSource` implements greedy `->`, `=>`, and `==`; contiguous rational tokens; ASCII identifiers; punctuation; comments; EOF token accounting; and source/token limits.
- CI's fixture generator calls the actual Python `_Lexer`, then the Lean fixture runner compares token classes, values, offsets, line/column spans, and unexpected-character results.
- The corpus has 10 cases. One case enumerates every whitespace code point in the explicit set; others cover CRLF, CR-only and Unicode separators, comments, greedy symbols, rational adjacency, non-whitespace Unicode, and astral characters.
- Post-merge CI [51089142511](https://github.com/RFT-SIRM/ARITHION/actions/runs/51089142511) passed: 325 Python tests and 11 Lean build jobs; all 10 lexer cases were accepted by the Lean reference.
- Boundary: this is finite cross-implementation evidence for the tokenizer. It is not a proof of Python lexer equivalence for arbitrary strings or a parser/AST refinement theorem.

## Source expression/type parser — Lean reference and Python fixture agreement

PR [#19](https://github.com/RFT-SIRM/ARITHION/pull/19) added a Lean parser for the v0.1 expression and type grammar.

- Merge commit: `e858d35b41c11cde3385fd46eefa524cfa65984a`.
- `Arithion.SourceParsing.ParsedExpr` keeps names as source strings and every expression's source span. This is intentionally pre-resolution: it does not allocate numeric binder/global IDs or build module namespaces.
- The parser handles numeric/Boolean literals, identifiers, addition, multiplication, equality, one-argument calls, lambdas, and non-recursive local lets.
- Precedence matches Python: equality 5, addition 10, multiplication 20, application 30; binary operations are left-associative.
- Types cover `Rat`, `GaussianRat`, `Bool`, and nested `Fn(domain,codomain)`.
- Exact rational reduction, nonzero denominators, unary minus only before a literal, 128-character identifiers, reserved words, recursive parser/type depth, and a separate iterative AST-depth limit are checked.
- Parentheses replace only the outer node span, matching the immutable Python AST behavior.
- CI fixtures are generated from the production Python `_Lexer` and `_Parser`; Lean compares expression ASTs, source type trees, all spans, and expected diagnostic codes/spans.
- The corpus has 23 expression cases and 9 type cases. This is finite conformance evidence, not a proof of arbitrary-input parser refinement.
- Push CI [51094432363](https://github.com/RFT-SIRM/ARITHION/actions/runs/51094432363), PR CI [51094762296](https://github.com/RFT-SIRM/ARITHION/actions/runs/51094762296), and post-merge CI [51094999308](https://github.com/RFT-SIRM/ARITHION/actions/runs/51094999308) passed; post-merge Lean build used 12 jobs and the full Python suite had 325 tests.

## Source module parser — Lean reference and Python fixture agreement

PR [#20](https://github.com/RFT-SIRM/ARITHION/pull/20) extended the Lean pre-resolution parser to complete v0.1 modules.

- Merge commit: `a5c436ea8c89710d6a6ff19e284a51f5f385a9b1`.
- `ParsedModule` retains the dotted module name, ordered imports, ordered value/function declarations, optional final `run` expression, and complete source span.
- `ParsedDeclaration` preserves source declaration names, function parameter names, structural types, expressions, and declaration spans. No numeric resolver IDs are assigned.
- Imports are parsed only before declarations; `run` is optional, unique, and final. Value/function declarations share one namespace.
- Duplicate declarations are rejected with `E_DUPLICATE_DECLARATION`; the error retains the second declaration's primary span and the first declaration's `previousSpan`.
- The fixture generator calls production Python `parse_module`; Lean compares complete module AST JSON, ordered imports/declarations, nested expression/type ASTs, all spans, diagnostic codes, and previous-declaration spans.
- The generated corpus contains 26 module cases, in addition to 23 expression cases and 9 type cases.
- Push CI [51096478103](https://github.com/RFT-SIRM/ARITHION/actions/runs/51096478103), PR CI [51096911439](https://github.com/RFT-SIRM/ARITHION/actions/runs/51096911439), and post-merge CI [51097110241](https://github.com/RFT-SIRM/ARITHION/actions/runs/51097110241) passed; post-merge Lean build used 12 jobs and the full Python suite had 325 tests.
- Boundary: this is finite cross-implementation regression evidence. It does not prove parser correctness or Python-to-Lean parser refinement for arbitrary bounded source input.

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

Regression coverage: the project suite now contains 325 unit tests. The independent source-AST/certificate regression covers the complete bounded serialized expression grammar, source type forms, four-module transitive imports, direct-import-only visibility, precedence/associativity, nested calls, and repeated-name binder identity. The CI runs `examples/module_execution.py`, which compiles and executes a two-module program exactly.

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

This is a theorem about the formal Lean model and its explicit ordering premises. It does not establish that the Python resolver or Kahn-style sorter constructs a proof of `SourceDeclarationsOrdered`. Parsing, graph construction, direct-import namespace construction, identifier allocation, actual module/declaration ordering, and the correspondence to Python runtime evaluation remain outside that formal proof. The later Lean operational-simulation theorem covers the explicit source/core models, not those Python components. Source programs are not `KERNEL-CHECKED` merely because they compile.

## Source-program certificate v1 and flattened-program typing — verified

PR [#15](https://github.com/RFT-SIRM/ARITHION/pull/15) added a separately versioned source-program certificate v1 while preserving the resolver-v2 format.

- Merge commit: `d3305c6133dbad6847ef79d275b9c4b431036dc4`.
- The v1 envelope embeds resolver v2 unchanged and adds the root `run` AST, run-local binder IDs, occurrence evidence, and the root result type.
- The Lean decoder checks exact binder paths/IDs, run-variable paths/IDs, root namespace resolution, and root-run typing.
- The exporter requires a successfully compiled, typed root expression; negative tests reject programs with no run expression or an ill-typed run.

PR [#16](https://github.com/RFT-SIRM/ARITHION/pull/16) extended the certificate evidence to the complete reachable source program.

- Merge commit: `751e8e0c297931711da08ec2df51b536a3d51de1`.
- The Lean decoder flattens every reachable module's certified dependency-ordered declarations in canonical module order and checks all initializers from an empty context.
- It retains `SourceDeclarationsTyped` evidence for the whole flattened declaration sequence, checks the root run in that completed context, and derives `CoreHasType` for the complete nested-let lowering followed by the root run.
- Fixture CI verifies all 25 reachable declarations in the four-module corpus; root-run typing and forged result-type rejection are covered.
- This is model-level typing preservation; it is not parser/compiler refinement or runtime semantics.

## Source/core operational semantics — verified

PR [#17](https://github.com/RFT-SIRM/ARITHION/pull/17) added Lean big-step semantics and the source-to-core evaluation simulation theorem.

- Merge commit: `aaac6ba0d0d6244d4d1878e14c0d45602bb4e770`.
- `SourceEvaluates` and `CoreEvaluates` cover the resolved expression grammar: Rat, Gaussian-rational pairs, Bool, lookup, addition, multiplication, equality, lambda, application, and non-recursive let.
- `ValueCorrespondence` relates primitive values and closures structurally; `EnvironmentCorrespondence` preserves lexical binding order and shadowing.
- `EnvironmentCorrespondence.lookup` proves that lookup in related source/core environments returns related values.
- `lower_preserves_evaluation` proves that every source big-step evaluation is simulated by the structurally lowered core term, producing a corresponding result value.
- A regression derivation exercises a local let shadowing its lambda parameter.
- AxiomAudit: lookup uses `[propext]`; the simulation theorem uses `[propext, Classical.choice, Quot.sound]`.
- Trust boundary: the result is between two Lean models. It does not relate the Python evaluator, free-variable closure-capture optimization, Python compiler output, or arbitrary source strings to these models.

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
- Boundary: resolver-only v2 still omits the root `run` expression; the separately versioned source-program v1 carries and checks it. These checks validate the decoded Lean model; they do not prove Python parser/exporter refinement or Python runtime equivalence.

PR [#12](https://github.com/RFT-SIRM/ARITHION/pull/12) added an independent Python-AST-to-certificate oracle and a full-expression Lean fixture.

- Merge commit: `833ee57d717214f9185fb6908561798a92d06c36`.
- Post-merge Actions [51060908196](https://github.com/RFT-SIRM/ARITHION/actions/runs/51060908196) passed both jobs.
- The oracle parses source modules directly and independently projects module order, direct-import namespaces, global/binder IDs and paths, spelling, types, expressions, dependency edges, and ordered declarations; it does not call exporter or compiler-private helpers.
- Coverage includes all seven expression AST classes and all four source type forms. The source map includes an unreachable module and a root `run` expression.
- The rich source map compiles to a `Rat` result. Resolver certificate v2 intentionally omits the root `run` expression.
- CI decodes the generated rich three-module certificate in Lean and confirms exact path/ID correspondence for all 20 variable occurrences.
- This is finite implementation evidence, not a universal proof of the Python lexer/parser.

PR [#11](https://github.com/RFT-SIRM/ARITHION/pull/11) completed exact correspondence between JSON variable occurrence traversal and the decoded Lean `SourceExpr` tree.

- Merge commit: `9f18426a3bd5e2be70d701b745e85fd4f3b93b52`.
- Post-merge Actions [51056002404](https://github.com/RFT-SIRM/ARITHION/actions/runs/51056002404) passed both jobs.
- `sourceExpressionVariableKeys` independently projects variable paths/IDs from the decoded `SourceExpr` grammar.
- `decodedDocumentVariableKeys` and `resolvedVariableOccurrenceKeys` produce ordered keys `(module, declaration, path, ID)` from the decoded tree and JSON traversal respectively.
- `validateSourceNameResolution` rejects the document unless these sequences are exactly equal, including order and multiplicity.
- `ValidatedVariableOccurrences` retains the equality proof; `validatedVariableOccurrences_pathIdCorrespondence` exposes it as a reusable Lean theorem.
- `decodeResolverOrderDocumentWithEvidence` returns the dependent evidence bundle; the original document-only API and list-returning convenience API remain available.
- CI confirmed exact correspondence for the fixed one-module fixture (1 occurrence) and generated three-module fixture (11 occurrences).
- AxiomAudit reports `[propext, Classical.choice, Quot.sound]` for the equality theorem.

PR [#10](https://github.com/RFT-SIRM/ARITHION/pull/10) exposed proof-carrying source variable occurrence resolution.

- Merge commit: `a06a50b6b73d5f96e30d31956876e770c13f3293`.
- Post-merge Actions [51053532211](https://github.com/RFT-SIRM/ARITHION/actions/runs/51053532211) passed both jobs.
- `ResolvedVariableOccurrence` records module, declaration, structural expression path, exact spelling, supplied numeric ID, lexical environment, visible-global IDs, and a `SourceNameResolution` proof.
- `decodeResolverOrderDocumentWithOccurrences` returns the decoded document and these records. The original `decodeResolverOrderDocument` API remains backward-compatible.
- `resolvedVariableOccurrence_resolves` proves that the recorded inputs re-resolve to the supplied numeric ID.
- Lean fixture CI retained 1 occurrence in the fixed one-module fixture and 11 in the generated three-module fixture.
- AxiomAudit reports only `[propext]` for the new theorem.
- The nested lambda/local-let Python regression covers function-parameter, let, inner lambda, and imported-global IDs under repeated spelling shadowing.

PR [#9](https://github.com/RFT-SIRM/ARITHION/pull/9) completed exact structural binder path/ID correspondence.

- Merge commit: `8f44b27ad50f4deea366602c88fb5609010e84f1`.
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

## Next milestone: whole-module grammar and resolver correspondence

1. Extend `Arithion.SourceParsing` from expressions/types to complete v0.1 modules: `module` header, ordered imports, top-level value/function declarations, optional final `run`, and exact module/declaration/import spans.
2. Preserve the syntactic phase boundary: module AST nodes carry string names and declared source types; no numeric resolver IDs are assigned by parsing.
3. Generate module fixtures from production Python `parse_module` and compare complete module/declaration/import/run AST projections, spans, and diagnostic codes/spans with Lean. Include duplicate declarations, import placement, repeated/missing run, malformed module paths, and resource boundaries.
4. Prove the Lean module parser correct for arbitrary bounded token streams by induction over grammar productions; separately prove or establish checkable Python parser correspondence. Do not call finite fixture comparison universal parser refinement.
5. Then formalize the module graph: deterministic reachable-module order, cycle rejection, direct-import-only namespaces, ambiguity/shadowing rules, dependency ordering, and canonical IDs. Relate the Python compiler's actual resolver output to this Lean model.
6. Define the Python runtime closure relation against Lean closures, accounting for the Python free-variable capture subset rather than assuming whole-environment identity.
7. Prove Python compiler-output correspondence with the Lean lowering, then connect Python evaluation results to `CoreEvaluates`.
8. Preserve resolver certificate v2 and source-program certificate v1; do not reopen them without a concrete mismatch or soundness defect.

## Change discipline

Use one branch for one coherent change. Inspect the exact diff, perform local checks, then run one CI on the exact candidate revision. Do not start another commit while that CI is unresolved. Do not overstate Python implementation or regression tests as Lean proofs.
