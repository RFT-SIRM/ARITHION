# Arithion — continuation handoff

Read the live default branch, this file, and the latest Actions run before changing source.

## Canonical state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Baseline HEAD before the parser branch: `0f948b8c7bb9ef07312d143d17ce1311bcae8e68`.
- Baseline CI: [50917815732](https://github.com/RFT-SIRM/ARITHION/actions/runs/50917815732), Python and Lean PASS.
- Parser branch: `research/source-language-parser-v0.1`.
- Keep the parser branch isolated until its exact diff and one CI pass are confirmed.

## Included baseline

The baseline contains canonical core serialization, bounded Q-equality proof kernel, proof-object v1, independent Fraction verifier, Lean formalization of the closed rational equality relation and pair arithmetic, typed variables and local bindings, and a first-class non-recursive function core.

The function core is implemented and tested in Python. It is not part of the Lean Q-equality formalization.

## Source parser v0.1 in this branch

- Immutable source AST and bounded parser.
- Module header, dotted import declarations, top-level value/function declarations, optional final `run`.
- Types `Rat`, `GaussianRat`, `Bool`, and nested `Fn(domain,codomain)`.
- Exact rational literals, booleans, names, parentheses, `+`, `*`, `==`, one-argument calls, lambda, and non-recursive local `let`.
- Stable error codes with source spans and previous spans for duplicate declarations.
- Resource limits: 1,000,000 source characters; 100,000 tokens including EOF; 4,096 numeric digits; parser/type depth 128.

This is a parser only. It does not resolve imports, type-check declarations, lower to the core IR, or execute source programs. It has no Lean preservation proof.

## Next milestone: module resolution and elaboration

1. Accept explicit mapping from module paths to source text; no implicit filesystem search.
2. Resolve direct imports only; no transitive re-exports.
3. Reject missing modules, duplicate imports, ambiguous imports, local/import collisions, and import cycles.
4. Resolve top-level declaration dependencies deterministically; reject cycles.
5. Lower only to existing `Var`, `Let`, `Lambda`, and `ApplyFunction` nodes.
6. Run `infer` on each declaration and the final term before evaluation.
7. Add multi-module execution tests and negative tests for each resolver diagnostic.
8. Keep the closed Q-equality language and kernel identifier unchanged. Do not call elaboration proof-checked without a source-to-IR preservation theorem.

## Change discipline

Use one branch for one coherent, reviewable task. Inspect exact diffs, perform local checks, then run one CI on the exact candidate revision. Do not start more work while that CI is unresolved. Never overstate regression tests or Python implementation as Lean proofs.
