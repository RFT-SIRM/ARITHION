# Independent Q proof-object verifier

Status: IMPLEMENTED as a second Python implementation of proof-object v1 verification. This is differential implementation evidence, not a machine-verified proof of either implementation.

## Independence boundary

\`arithion.core.independent_proof_verifier\` imports neither \`proof_kernel\` nor \`proof_object\`. It parses canonical bytes itself, validates the envelope and digest itself, reconstructs syntax as immutable tuples, and evaluates rational expressions with Python's standard-library \`fractions.Fraction\`.

The primary checker uses its own integer-pair arithmetic and proof AST. The independent checker uses Fraction and a separately written wire-format parser. They share only the published proof-object v1 grammar and kernel rule specification.

## Verification

The verifier independently enforces:
- strict UTF-8 and canonical compact sorted-key JSON;
- duplicate-key, float, non-standard constant, unknown-field and unknown-tag rejection;
- exact format, version and kernel identifier;
- SHA-256 integrity check;
- canonical reduced rational strings with positive denominators;
- depth, total-node, integer-digit and document-byte limits, with decimal parsing independent of process-wide runtime integer-string conversion limits;
- syntactic transitivity and exact proof/statement correspondence;
- exact normalization via Fraction;
- intermediate numerator and denominator digit limits after every arithmetic operation, checked using integer bounds rather than decimal conversion.

## Evidence

The test suite compares both implementations on all seven proof constructors and a deterministic corpus of 160 generated rational equalities. It compares the independently derived expression trees, and feeds both verifiers the same table-driven negative corpus covering format/version/kernel, unknown fields/rules, false normalization, malformed fractions, statement mismatch, invalid transitivity, and excessive depth.

This is independent implementation cross-checking, not formal verification: both programs execute on CPython and rely on the Python runtime. The verifier is an audit oracle and is not silently substituted for the designated v0.1 kernel. Evidence label: DIFFERENTIALLY-CHECKED (Q-EQUALITY v0.1).

No new proof rules or mathematical claims are introduced.
