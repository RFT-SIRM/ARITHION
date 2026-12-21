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

## Next milestone: source language and modules

This is still open. No parser, module resolver, source compiler, or source-level elaboration layer was included in PR #1. A prior design draft was not committed or verified; treat it as unimplemented.

Proceed in this order:
1. Specify source syntax, module declarations, imports, source spans, and stable structured diagnostic codes.
2. Define namespace policy, deterministic import resolution, and whether re-exports exist. Reject import cycles and recursive declarations in the first version.
3. Parse into a separate source AST; keep the existing typed core IR unchanged.
4. Lower declarations and expressions into the existing `Var`/`Let`/`Lambda`/`ApplyFunction` nodes.
5. Resolve every name and validate annotations; run `infer` on each declaration and on the final lowered program before evaluation.
6. Add negative tests for missing/duplicate/ambiguous names, import/declaration cycles, invalid annotations, parser depth/size bounds, and source-span correctness; add multi-module end-to-end examples.
7. Only claim proof-checked elaboration after a formal preservation theorem and an explicit source-to-IR correspondence are implemented.

## Change discipline

Work directly from the default branch for sequential tasks unless a reviewable isolated change is genuinely needed. Do not create multiple concurrent CI runs. Make one coherent change, inspect its exact diff, run one CI, and do not start another change while that CI is unresolved. Preserve the closed Q-equality proof language and its kernel identifier unless a separately justified versioned change is required.
