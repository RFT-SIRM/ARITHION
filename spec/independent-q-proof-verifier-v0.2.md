# Independent Q proof-object verifier v0.2

Status: IMPLEMENTED and TESTED as a second Python implementation of the conditional proof-object v2 verifier. This is differential implementation evidence, not a machine-verified proof of either Python implementation.

## Independence boundary

`arithion.core.independent_proof_verifier_v2` imports neither `arithion.core.proof_kernel_v2` nor `arithion.core.proof_object_v2`. It parses canonical proof-object v2 bytes independently, validates the complete envelope and digest, reconstructs expressions as immutable tuples, and evaluates closed rational expressions with Python's standard-library `fractions.Fraction`.

The primary checker uses integer-pair arithmetic and its own proof AST. The independent verifier uses Fraction arithmetic and a separately written JSON/wire-format parser. They share only the published v0.2 kernel rules and proof-object v2 format specification.

## Independent verification

The verifier independently enforces:

- strict UTF-8, canonical compact sorted-key JSON, and exact envelope/context field sets;
- duplicate-key, float, non-standard constant, unknown-field, and unknown-tag rejection;
- exact format, version, and kernel identifier;
- SHA-256 validation over the complete context, statement, and proof;
- canonical sorted unique ASCII variable names and exact variable/assumption index bounds;
- canonical reduced rational strings with positive denominators;
- all seven retained proof constructors plus `assume`;
- syntactic transitivity and exact proof/statement correspondence;
- closed-expression-only normalization with exact Fraction evaluation;
- maximum 4,096 variables, 128-character identifiers, depth 96, combined 20,000-node budget, 4,096-digit integer components, and 2 MiB document size;
- intermediate numerator and denominator bounds after every Fraction operation.

The returned `IndependentResultV2` retains the variable table, ordered assumptions, derived endpoint syntax, kernel identifier, and digest. It exposes `is_conditional` when the assumption list is non-empty; assumptions are never silently removed.

## Differential and adversarial evidence

The test suite compares the primary codec/kernel and the independent verifier on all eight v0.2 proof rules, 160 deterministic generated conditional contexts, and 160 generated closed arithmetic normalizations. It sends a shared negative corpus through both implementations, including malformed contexts, invalid indices, unknown tags/fields, altered statement/context, invalid transitivity, false normalization, variable-bearing normalization, noncanonical JSON, duplicate keys, rational bounds, depth, node, and byte limits.

These tests are finite differential evidence. Both implementations execute on CPython and rely on the Python runtime. Neither has been formally verified against the Lean model. The Lean theorem establishes soundness of the abstract calculus, not Python source refinement. The v0.2 Python implementations remain in the trusted computing base.

A non-empty context means the result is **CONDITIONALLY-KERNEL-CHECKED (Q-EQUALITY v0.2)**. The independent verifier does not establish the assumptions or their consistency. The digest is not a signature.
