# Arithion — continuation handoff

Read this file before changing code. Fetch the actual branch head and latest CI first.

## Verified serialization v1 state

- Repository: \`RFT-SIRM/ARITHION\`.
- Feature branch: \`research/canonical-serialization-v1\`.
- Verified implementation commit: \`4b638c7eb7d3f23215c4df80fdf506a04220fccc\`.
- Successful CI for that exact SHA: \`50880279813\`.
- Unit tests: 140 passed.
- Package installation, source/example/test compilation, and all six existing exact mathematical examples passed.
- The earlier successful run \`50880116738\` exercised the same source tree; final verification is run \`50880279813\` for the final commit SHA.

## Implemented foundation

Exact Q and Q(i); explicit algebraic signatures and law-evidence profiles; finite indices; vectors, matrices, block matrices, linear maps; typed IR and checker-before-evaluator; recursive tensor trees and Kronecker maps; associator, symmetry, tensor unit, unitors and inverses; finite checks of pentagon, hexagons, naturality and triangle.

Evidence labels remain important: field laws are ASSUMED; coherence identities are FINITE_TESTED. There is no trusted proof kernel or certificate checker.

## Canonical serialization v1

Public API:
- \`dumps_type(type_) -> bytes\`, \`loads_type(data) -> Type\`;
- \`dumps_value(value, type_) -> bytes\`, \`loads_value(data) -> (value, Type)\`;
- \`dumps_term(term) -> bytes\`, \`loads_term(data) -> Term\`.

Wire format: strict canonical UTF-8 JSON, format identifier \`arithion-core\`, version 1, document kinds \`type\`, \`value\`, and \`term\`. Arbitrary-precision integers in payloads are canonical decimal strings. Rational values are reduced with positive denominator; Q(i) is encoded as two rationals. Recursive tensor types and the distinguished unit remain distinct. Matrix dimensions and row-major data are explicit. Structural tensor maps include endpoint trees and a bijective permutation. Typed terms use stable explicit tags.

Decoder rejects duplicate keys, noncanonical JSON, floats, unknown tags/fields/versions, booleans in integer positions, malformed dimensions, non-reduced fractions, invalid permutations, unsupported runtime objects, and ill-typed terms. It constructs only allow-listed types and terms; no dynamic imports, execution, or pickle.

Serialization is data interchange, not a proof certificate or trusted verification boundary.

## Scope and evidence

- v1 supports the currently implemented closed core terms and values only.
- Unsupported future nodes must be rejected until explicitly added to the wire specification and tests.
- Canonical byte fixtures, round-trip tests, exact large-rational and Q(i) tests, malformed-input tests, type/value mismatch tests, and all term-constructor round trips are in \`tests/test_serialization.py\`.
- CI 50880279813 confirms 140 unit tests, compilation, and all six examples. Local \`git clone\` could not be run in this environment because DNS resolution for github.com failed; do not claim a local full test run.
- No source research repositories were modified.

## Next architectural milestone: proof-object boundary

Do not jump immediately to a parser, optimizing compiler, GPU backend, or broad theorem prover. The next task is to design and specify a minimal proof-object format plus a small independent verifier boundary.

First decide:
1. Which propositions and judgments the kernel accepts.
2. Which inference rules are primitive and which are derived.
3. How contexts, assumptions, substitutions, and variable binding are represented.
4. How exact computation certificates differ from deductive proof objects.
5. Which axioms are trusted, versioned, and visible in every proof artifact.
6. How kernel soundness assumptions and the trusted computing base are documented.

A safe first implementation could be a tiny simply typed equality fragment over exact rational constants, with explicit reflexivity, symmetry, transitivity, congruence, and a separately specified checked rational-normalization certificate. Do not claim field-theoretic or tensor-coherence theorems until the kernel has the required semantics and independently checks their proof objects.

Keep the verifier small, deterministic, total on bounded inputs, and independent from the evaluator. Add negative tests for malformed terms, unknown rules, type mismatch, invalid substitutions, and false certificates. Preserve the distinction between ASSUMED algebraic laws, FINITE_TESTED calculations, and FORMALLY_PROVED kernel-checked results.

Continue on a feature branch and run one CI. Do not modify Evgeny-Theorem, Phi-Genesis, General-Field-Theory, or cosmology repositories.
