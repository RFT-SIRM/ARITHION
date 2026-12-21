# Arithion — continuation handoff

Read this file first. Fetch the live default branch, active feature branch, and latest CI before changing anything.

## Verified foundation

- Repository: \`RFT-SIRM/ARITHION\`.
- Default branch: \`Основной\`.
- Current audit base before independent verifier: \`32baf70dd9906349e075a60f1226ec1223683126\`.
- Prior audit CI: \`50884063165\`, 179 tests, compilation and seven exact examples, successful.
- Core serialization v1: branch \`research/canonical-serialization-v1\`, implementation \`4b638c7eb7d3f23215c4df80fdf506a04220fccc\`, CI \`50880279813\`.

## Mathematical core and proof kernel

Exact Q and Q(i); finite indices, vectors, matrices, block matrices, linear maps, typed IR, recursive tensor trees/maps, associator, symmetry, distinguished tensor unit and unitors. Tensor coherence checks remain FINITE_TESTED; field laws remain ASSUMED.

The designated Q-equality kernel v0.1 checks closed rational equalities using integer-pair arithmetic. Its Python implementation remains in the trusted computing base and is not machine-verified. Proof-object v1 records the statement, proof tree, exact kernel identifier and SHA-256 integrity digest; the digest is not a signature.

## Independent verifier milestone

- New module: \`src/arithion/core/independent_proof_verifier.py\`.
- New tests: \`tests/test_independent_proof_verifier.py\`.
- Specification: \`spec/independent-q-proof-verifier-v0.1.md\`.
- The second implementation imports neither \`proof_kernel\` nor \`proof_object\`; it uses \`fractions.Fraction\`, a separate canonical JSON parser, tuple-based syntax, and its own proof-rule evaluator.
- It is an audit oracle only. It does not replace the named kernel and does not establish machine-verified soundness.
- Tests compare seven primitive rules and 160 deterministic rational expressions, plus malformed/forged documents.
- Conformance tests assert both implementations derive the same ordered expression trees and reject the same table-driven negative corpus (format/version/kernel, unknown fields/rules, false normalization, denominator errors, statement mismatch, bad transitivity, and excessive depth).
- Follow-up hardening: intermediate Fraction arithmetic is bounded by integer comparison rather than decimal conversion; a regression constructs individually valid 4096-digit operands whose product exceeds the configured limit and checks that both verifiers reject it.

## Verification discipline

Run one feature-branch CI after implementation commit. Inspect actual test count, compile result and every exact example. Do not claim local tests ran without a local clone. Do not merge to default branch automatically or modify research source repositories. Update this handoff only with actual final SHA and run ID.

## Next milestone

Review arithmetic resource-growth behavior and proof-kernel soundness boundary. Do not widen the proof logic until the two implementations have been differentially exercised and a formalization target is selected.
