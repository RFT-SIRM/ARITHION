# Trust boundary and evidence policy

Arithion must distinguish the correctness of a computation from the correctness of a general mathematical theorem.

## Intended trust model

- The **proof checker** is the minimal component that should decide whether a supplied proof object is valid.
- The **elaborator, optimizer, and code generators** are not trusted to assert theorems. Their output must be checked or justified by independently validated certificates.
- An **exact interpreter** computes values in an explicitly exact domain. It can establish a concrete finite equality when both sides are fully evaluated, but it does not establish a universally quantified theorem.
- An **approximate backend** must identify its arithmetic model and error contract. Approximate values cannot be silently coerced into exact values.

## Evidence labels

Every substantial result in the project should use one of these labels:

- \`SPECIFIED\` — stated in the language or mathematical specification.
- \`IMPLEMENTED\` — executable implementation exists.
- \`TESTED\` — regression tests exercise the implementation.
- \`EXACT-COMPUTATION\` — a finite computation was carried out in exact arithmetic.
- \`CERTIFICATE-CHECKED\` — a small checker validated a certificate.
- \`FORMALLY-PROVED\` — a proof object was accepted by the designated proof kernel.
- \`NUMERICALLY-APPROXIMATED\` — result depends on approximate numerical arithmetic.
- \`OPEN\` — not established.

Passing unit tests is not the same as \`FORMALLY-PROVED\`. A matrix identity checked for one concrete matrix is not a proof for all matrices.

## Current state

The Python implementation is a reference semantics and test target. It is not currently designated as the trusted proof kernel. No claim is made that the current code can validate arbitrary theorem certificates.
