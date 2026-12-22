# Arithion — continuation handoff

Start from the live default branch and this file. Verify the latest Actions run before changing source.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Source/compiler integration HEAD: `3198bc90d7d8298245bfec9d939234ff4803ad4b`.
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
- No open pull requests remain.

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

## Next milestone: formal source-to-IR preservation

1. Define the source typing judgment and the exact correspondence between source lexical scopes and core typing/runtime environments.
2. State the module resolver's assumptions: explicit finite source map, validated reachable graph, direct-import namespace policy, and acyclic declaration dependencies.
3. Prove expression elaboration preserves typing for rational/boolean literals, names, addition, multiplication, equality, function application, lambdas, and local lets.
4. Prove each top-level declaration's lowering preserves its declared type under the dependency environment.
5. Prove lowering the complete acyclic declaration graph into nested core `Let` bindings preserves the root module's result type and denotation.
6. Keep the closed Q-equality kernel and identifier unchanged. Source-to-IR preservation is a separate theorem boundary.
7. Add Lean modules and CI targets only after theorem statements and semantic definitions have been reviewed. Until then the source frontend remains Python-tested, not formally verified.

## Change discipline

Use one branch for one coherent change. Inspect the exact diff, perform local checks, then run one CI on the exact candidate revision. Do not start another commit while that CI is unresolved. Do not overstate Python implementation or regression tests as Lean proofs.
