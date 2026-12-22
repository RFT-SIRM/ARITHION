# Arithion — continuation handoff

Start from the live default branch and this file. Verify the latest Actions run before changing source.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Verified squash-integration commit: `c508ff0c68ddb81a7f9f5df5f6e785093485c214`.
- Handoff metadata was refreshed after the merge; its verification run is [50917623132](https://github.com/RFT-SIRM/ARITHION/actions/runs/50917623132).
- Integration PR: [#1](https://github.com/RFT-SIRM/ARITHION/pull/1), merged by squash on 2026-12-21.
- Squash source revision: `6af5854232f01a7b6db16249dac3e03796a199ab`.
- The squash commit tree is identical to the verified source-branch tree: `696336a5e2343dc0b824e6abb375705aeef00858`.
- Source branch retained for traceability: `research/lean-q-equality-v0.1`; its tree matches the default branch, but its history is not an ancestor of the squash commit.
- PR CI: [50916935207](https://github.com/RFT-SIRM/ARITHION/actions/runs/50916935207) — Python and Lean jobs passed.
- Post-merge CI on the default branch: [50917102420](https://github.com/RFT-SIRM/ARITHION/actions/runs/50917102420) — Python and Lean jobs passed.
- No open pull requests were present immediately after the merge.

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

The post-merge workflow `50917102420` on exact default HEAD `c508ff0c68ddb81a7f9f5df5f6e785093485c214` completed successfully:
- Python: all 239 unit tests passed.
- `compileall`: passed.
- All seven exact examples: passed.
- `lake build Arithion`: passed.
- `formalization/Arithion/AxiomAudit.lean`: passed.

The axiom audit reports `[propext, Classical.choice, Quot.sound]` for `normalizesTo_sound`, `sound`, `canonical_normalization_sound`, `addPair_toRat`, `multiplyPair_toRat`, and `evalPairExpr_toExpr`. `negatePair_toRat` has no reported axiom dependencies. Do not call the full development axiom-free.

The unsigned provenance records are:
- `spec/provenance/q-equality-v0.1-2026-12-22.json`
- `spec/provenance/function-core-v0.1-2026-12-22.json`

They identify source revisions, blob hashes, CI runs, commands, outcomes, and the stated trust boundary. They are not signatures or proof of Python-to-Lean refinement.

## Trust boundary

Lean formalizes the closed Q-equality semantics and selected rational-pair operation correspondences. It does not prove the Python source, JSON parser, typed IR, function closures, or general evaluator. Tensor coherence remains finite-tested; algebraic law profiles retain their stated evidence status.

## Source language v0.1

A bounded parser and immutable source AST have been implemented on branch `research/source-language-parser-v0.1`, commit candidate `b6ee6fb0e631941596e21a49384d1a03f76664a6`.

- Module headers, dotted import declarations, top-level value/function declarations, and an optional final `run`.
- Types: `Rat`, `GaussianRat`, `Bool`, and nested `Fn(domain,codomain)`.
- Integer/rational literals, booleans, names, parentheses, `+`, `*`, `==`, one-argument calls, lambdas, and non-recursive local `let`.
- Stable parse diagnostics with source spans and prior span on duplicate declarations.
- Resource bounds: 1,000,000 source characters, 100,000 tokens including EOF, 4,096 numeric digits, and parser/type depth 128.
- Local parser-specific regression tests: 28 PASS in an isolated Python package harness. Full project CI is still required to establish integration.

The parser only constructs source AST. It does not resolve imports, load files, type-check declarations, lower to the core IR, or execute source programs. It is not Lean-proved.

## Next milestone: deterministic module resolution and typed elaboration

1. Accept an explicit mapping from dotted module paths to source text; perform no implicit filesystem search.
2. Resolve direct imports only in v0.1; no transitive re-exports.
3. Reject missing modules, duplicate imports, ambiguous names, local/import collisions, and import cycles using stable diagnostics.
4. Resolve top-level declaration dependencies deterministically and reject recursive declaration cycles.
5. Lower only into existing `Var`, `Let`, `Lambda`, and `ApplyFunction` core nodes.
6. Check each declaration and the final lowered term with `infer` before evaluation.
7. Add multi-module execution tests and targeted negative cases for resolver errors.
8. Preserve the closed Q-equality language and its kernel identifier. Do not call source elaboration proof-checked without a separate preservation theorem.

## Change discipline

Use one branch for one coherent change. Inspect the exact diff, perform local checks, then run one CI on the exact candidate revision. Do not start another commit while that CI is unresolved. Do not overstate Python implementation or regression tests as Lean proofs.
