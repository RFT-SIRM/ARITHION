# Arithion — continuation handoff

Start from the live default branch and this file. Verify the latest Actions run before changing source.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Source/compiler integration HEAD: `3198bc90d7d8298245bfec9d939234ff4803ad4b`.
- Source-resolver merge candidate: `research/source-type-preservation-v0.1`, maintained as one squashed changeset on top of `Основной`.
- Pre-squash implementation snapshot: `8523206f4ae6e24e8b1f0085e16ef23181b850aa`; exact Actions run [51033622795](https://github.com/RFT-SIRM/ARITHION/actions/runs/51033622795) completed with both jobs successful. The cleaned squash revision has its own CI gate before merge.
- Default branch remains unchanged at `e60c96733b604b4079b9dadbef85366100a3e39f`.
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
- Keep one pull request for the source-preservation merge candidate; do not create duplicate or parallel PRs.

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

## Source resolver-order certificate v2 — cleaned merge candidate

Feature branch: `research/source-type-preservation-v0.1`.

- The merge candidate is one squashed changeset based on `Основной`; intermediate repair commits and the failed uniqueness-proof experiment are excluded from merge history.
- The source implementation is the verified snapshot `8523206f4ae6e24e8b1f0085e16ef23181b850aa`; Actions run [51033622795](https://github.com/RFT-SIRM/ARITHION/actions/runs/51033622795) completed successfully for both jobs.
- Python: 312 unit tests, `compileall`, and all nine exact examples passed.
- Lean: all nine build targets completed; fixed one-module and generated three-module v2 fixtures decoded; fourteen single-module and eleven multi-module malformed variants were rejected.
- The axiom audit completed; dependency details are recorded below.

Certificate format and executable decoder:

- `export_resolver_order_certificate(sources, root_module)` emits resolver certificate v2. The v1 specification remains frozen; the v2 decoder rejects v1 records.
- Every variable occurrence carries its source spelling beside its numeric name ID. Lexical binder records carry spelling, structural path, and numeric ID.
- The decoder resolves an occurrence to the nearest matching lexical binder first. Otherwise it considers only same-module or direct-import global entries with the exact declaration spelling. Zero or multiple candidates do not resolve; the supplied numeric ID must equal the unique result.
- It checks canonical name-table IDs and keys, direct-import visibility, namespace collisions, binder paths, exact fields, canonical rational values, module order, dependency edges, and identical declared/ordered declaration records.
- Adversarial fixtures cover function-parameter shadowing, nested same-spelling binders, direct-import globals, local/import shadowing, ambiguous imports, and a spelling paired with another valid imported ID.

Formal results:

- `NearestLexicalBinding`, `nearestLexicalName_sound`, and `nearestLexicalName_complete` specify and prove nearest lexical lookup.
- `SourceNameResolution`, `resolveSourceName_sound`, and `resolveSourceName_complete` specify and prove the abstract nearest-binder-or-unique-global rule.
- `sourceNameIdMatches_sound` and `sourceNameIdMatches_complete` connect accepted numeric IDs to that relation. These six resolver theorems depend only on `propext`.
- `mem_visibleGlobalEntries_iff` characterizes the executable global-candidate filter: a returned entry belongs to the name table and satisfies the filter. Three projection theorems establish that every candidate is global, has the exact declaration spelling, and belongs to the current module or a direct import.
- The four candidate-membership audit entries depend on `propext`, `Classical.choice`, and `Quot.sound`; this dependency is recorded, not hidden.
- A separate theorem that accepted global-key and namespace invariants imply at most one visible entry is not included. The executable decoder still rejects an ambiguous candidate list; this is a formal strengthening left open, not a completed result.

Trust boundary and remaining obligations:

The formal resolver relation is proved for the candidate-ID list it receives, and the Lean decoder's filter is characterized. The Python parser, namespace builder, and exporter are not yet proved to construct that environment faithfully from the original source files. The root module's final `run` expression remains outside the certificate. Source-text fidelity, source typing as executed by Python, and source-to-core denotational preservation remain distinct proof obligations.

## Next milestone: close the source-to-certificate bridge

1. Prove that accepted global-key and namespace checks imply at most one matching visible global entry; keep the proof separate from executable ambiguity rejection.
2. Relate the decoded module/import environment and name table to the source compiler's namespace construction.
3. Prove that Python parsing and certificate export preserve each identifier spelling and its resolved global/binder ID.
4. Then prove source-to-core denotational preservation, including the root `run` expression. Until then, retain the explicit trust boundary and do not call the full elaborator proof-checked.

## Change discipline

Use one branch for one coherent change. Inspect the exact diff, perform local checks, then run one CI on the exact candidate revision. Do not start another commit while that CI is unresolved. Do not overstate Python implementation or regression tests as Lean proofs.
