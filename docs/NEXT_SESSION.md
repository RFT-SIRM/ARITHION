# Arithion — continuation handoff

Read this file first. Fetch the live default branch, active feature branch, and latest CI before changing anything.

## Verified foundation

- Repository: \`RFT-SIRM/ARITHION\`.
- Default branch: \`Основной\`.
- Kernel-audit baseline: \`d56d46be85802bc0fa1925794c59a3ba48d94a4d\`.
- Successful CI: \`50882320126\`, 161 tests, compilation, six exact examples.
- Core serialization v1: branch \`research/canonical-serialization-v1\`, implementation \`4b638c7eb7d3f23215c4df80fdf506a04220fccc\`, CI \`50880279813\`, 140 tests.

## Mathematical core and proof kernel

Exact Q and Q(i); algebraic signatures with evidence labels; finite indices, vectors, matrices, block matrices, linear maps, typed IR, recursive tensor trees/maps, associator, symmetry, distinguished tensor unit and unitors. Tensor coherence checks remain FINITE_TESTED; field laws remain ASSUMED.

The independent Q-equality kernel accepts closed rational equalities only. Rules: reflexivity, symmetry, transitivity, additive/multiplicative/negation congruence, exact normalization. Python implementation remains in the trusted computing base and is not machine-verified.

## Proof object v1

- Format: \`arithion-proof-object\`, version 1.
- Kernel ID: \`arithion-q-equality/0.1\`.
- Separate from core data serialization.
- Envelope records declared equality, proof tree, kernel ID and SHA-256 over canonical body.
- Reader enforces canonical UTF-8 JSON, exact field sets, supported version/kernel, digest, allow-listed tags, and resource bounds; then reruns the kernel and compares its derived judgment with the declared statement.
- Digest is integrity/content identity only, not signature, author attestation or proof of truth.
- No variables, hypotheses, Q(i), matrix/tensor rules, abstract axioms or imports.

Files:
- \`src/arithion/core/proof_object.py\`
- \`tests/test_proof_object.py\`
- \`examples/proof_object.py\`
- \`spec/proof-object-v1.md\`

## Verification discipline

Run one feature-branch CI after implementation commit. Inspect test count, compilation, all six old exact examples and the new proof-object example. Do not claim local tests ran without a local clone. Do not merge to default branch automatically or modify research source repositories. Update this handoff only with actual final SHA and run ID.

## Latest audit follow-up

The proof-object parser now normalizes malformed UTF-8-surrogate escapes, extreme JSON integer conversion failures, and unsupported input types into the public ProofObjectError boundary. The exact rational kernel already has a deterministic independent Fraction oracle test (seed 20261221, 128 generated expression pairs); that is differential regression evidence, not a proof of the Python kernel's own soundness. See the kernel and proof-object tests.

## Next milestone

Continue independent review of the Python kernel and arithmetic boundary. Prefer a second implementation or verified kernel over widening the logic. Preserve distinctions between ASSUMED, FINITE_TESTED, EXACT-COMPUTATION and KERNEL-CHECKED.
