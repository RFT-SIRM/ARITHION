# Arithion — continuation handoff

Read this file before changing code. Fetch the actual branch head and latest CI first; this file is a handoff, not an authority over live repository state.

## Last verified baseline before serialization v1

- Repository: \`RFT-SIRM/ARITHION\`.
- Branch: \`Основной\`.
- Baseline HEAD: \`9a7ff08325264e90d97d3280783e019132447927\`.
- Successful CI for that SHA: \`50878402253\`.
- Unit tests: 119 passed; compileall and all six exact examples passed.
- The preceding code baseline \`605aa1df304f2c9880c3f6842505915ee5845aa4\` also passed CI \`50877918004\`.

## Implemented foundation

Exact Q and Q(i) scalar values; explicit algebraic signatures and law-evidence profiles; finite indices; vectors, matrices, block matrices, linear maps; typed IR and checker-before-evaluator; recursive tensor trees and Kronecker maps; associator, symmetry, tensor unit, unitors and inverses; finite checks of pentagon, hexagons, naturality and triangle.

Evidence labels remain important: field laws are ASSUMED; coherence identities are FINITE_TESTED. There is no trusted proof kernel or certificate checker.

## Current task: canonical serialization v1

A feature branch \`research/canonical-serialization-v1\` is being used so implementation CI can run before the default branch is changed. The intended API is:

- \`dumps_type(type_) -> bytes\`, \`loads_type(data) -> Type\`;
- \`dumps_value(value, type_) -> bytes\`, \`loads_value(data) -> (value, Type)\`;
- \`dumps_term(term) -> bytes\`, \`loads_term(data) -> Term\`.

Format: strict canonical UTF-8 JSON, identifier \`arithion-core\`, version 1, document kinds type/value/term. Arbitrary-precision integers in payloads are decimal strings. Rational values must be reduced with positive denominator; Q(i) has two rational components. Recursive tensor types and the distinguished unit must remain distinct. Matrix dimensions and row-major data are explicit. Structural tensor maps include source/target shapes and a bijective permutation. Terms use stable explicit tags and are re-type-checked after decoding.

The decoder must reject duplicate keys, noncanonical JSON, floats, unknown tags/fields/versions, booleans in integer positions, malformed dimensions, non-reduced fractions, invalid permutations, unsupported runtime objects, and ill-typed terms. It must not import or execute anything named by input, and must not use pickle.

Serialization is data interchange, not a proof certificate.

## Scope

- Do not start parser/compiler/GPU/proof-kernel work in this milestone.
- Do not modify the six source research repositories.
- Do not open a PR by default.
- Keep implementation isolated in \`src/arithion/core/serialization.py\`.
- Add deterministic byte fixtures, positive round-trip tests, and negative tests.
- Run local tests/examples when the source is available. If network or sandbox access prevents a local clone, say so explicitly; do not claim a local run.
- Run one GitHub Actions workflow on the feature branch and inspect its logs before merging to the default branch.
- Only update this handoff with the exact final SHA, run ID, test count, and example results after CI passes.

## After serialization

Next architecture decision should be an independently specified, minimal proof-object format and a small verifier boundary, not an immediate large parser or optimizing compiler. First define what a proof object means and which axioms/rules the checker trusts. Keep computation certificates distinct from formal proofs.
