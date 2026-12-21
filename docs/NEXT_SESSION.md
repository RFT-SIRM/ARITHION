# Arithion — continuation handoff

Read this file first. Always fetch the live default branch, feature branch, and latest CI before changing anything.

## Verified prior foundation

- Repository: \`RFT-SIRM/ARITHION\`.
- Default branch: \`Основной\`.
- Feature branch: \`research/canonical-serialization-v1\`.
- Serialization-v1 feature head before proof-kernel work: \`981beaef960b70375126d8bb0002d30dc4d6a54d\`.
- CI for that exact SHA: \`50880494876\`, completed successfully.
- Serialization implementation SHA: \`4b638c7eb7d3f23215c4df80fdf506a04220fccc\`; CI \`50880279813\`, success, 140 tests, compilation, six exact examples.
- Canonical serialization is data interchange, not a proof certificate.

## Implemented mathematical core

Exact Q and Q(i); algebraic signatures with law evidence; finite indices; vectors, matrices, block matrices and linear maps; typed IR and checker-before-evaluator; recursive tensor trees, Kronecker maps, associator, symmetry, distinguished tensor unit and unitors. Pentagon, hexagon, naturality and triangle are FINITE_TESTED, not universal formal proofs. Q and Q(i) field laws remain ASSUMED.

## Current milestone: proof kernel v0.1

Scope is intentionally tiny: closed rational expressions and equality judgments over Q only. Primitive proof rules are reflexivity, symmetry, transitivity, additive congruence, multiplicative congruence, negation congruence, and exact normalization certificates. There are no variables, hypotheses, binders, quantifiers, imports, abstract field axioms, or tensor propositions.

Implementation files:
- \`src/arithion/core/proof_kernel.py\` — independent checker, no dependency on evaluator, typed IR, serialization, matrix code, or law registry.
- \`tests/test_proof_kernel.py\` — positive and adversarial regression suite.
- \`spec/proof-kernel-v0.1.md\` — judgment, rule set, soundness boundary, limits, and non-goals.

The checker returns the exact equality it establishes. It enforces maximum depth, total node budget and integer digit bounds, rejects unknown node classes, and validates canonical rational representations. The normalization rule computes with integer arithmetic and gcd; it does not trust a claimed answer.

The intended soundness argument is induction over the proof constructors. The Python checker itself remains in the trusted computing base and is not machine-verified. Use the evidence label KERNEL-CHECKED (Q-EQUALITY v0.1), not an unqualified FORMALLY-PROVED claim.

## Verification discipline

- Do not claim local tests ran if GitHub DNS prevents a local clone.
- Run exactly one CI after the feature-branch implementation commit.
- Inspect the exact test logs, compileall, and example steps.
- Do not merge into the default branch automatically.
- Keep canonical serialization separate; do not call its JSON format a proof-certificate format.
- No source research repository should be modified.

## Next decision after kernel v0.1 passes

Review whether to add a small proof-object codec bound to the exact kernel grammar, or first independently review the checker and write a second implementation of its rational semantics. Do not add Q(i), variables, abstract field laws, or tensor theorems until the kernel boundary has been reviewed and versioned.
