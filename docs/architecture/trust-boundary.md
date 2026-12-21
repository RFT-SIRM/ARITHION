# Trust boundary and evidence policy

Arithion must distinguish the correctness of a computation from the correctness of a general mathematical theorem.

## Intended trust model

- The **proof checker** is intended to be the minimal component that decides whether a supplied proof object is valid.
- The **elaborator, optimizer, and code generators** are not trusted to assert theorems. Their output must be checked or justified by independently validated certificates.
- An **exact interpreter** computes values in an explicitly exact domain. It can establish a concrete finite equality when both sides are fully evaluated, but it does not establish a universally quantified theorem.
- An **approximate backend** must identify its arithmetic model and error contract. Approximate values cannot be silently coerced into exact values.

## Algebraic law declarations

An algebraic interface records its required laws explicitly. The built-in fields Q and Q(i) declare their standard field laws as ASSUMED. The Boolean semiring, permutation-group, and matrix-ring examples use explicit assumed profiles as test models.

A finite law check produces a separate FINITE_TESTED result. It does not rewrite an assumption as a proof and cannot establish a universally quantified identity. The result includes the number of tested cases and an explicit finite-sample scope.

The current runtime has no proof-kernel-issued law witness. A future FORMALLY-PROVED status must be backed by a certificate accepted by a designated trusted checker, not by a Python boolean or a successful unit test.

## Evidence labels

Every substantial result in the project should use one of these labels:

- SPECIFIED — stated in the language or mathematical specification.
- IMPLEMENTED — executable implementation exists.
- TESTED — regression tests exercise the implementation.
- FINITE_TESTED — finite cases have been checked; no universal result follows.
- EXACT-COMPUTATION — a finite computation was carried out in exact arithmetic.
- CERTIFICATE-CHECKED — a small checker validated a certificate.
- FORMALLY-PROVED — a proof object was accepted by the designated proof kernel.
- NUMERICALLY-APPROXIMATED — result depends on approximate numerical arithmetic.
- OPEN — not established.

Passing unit tests is not the same as FORMALLY-PROVED. A matrix identity checked for one concrete matrix is not a proof for all matrices.

## Current state

The Python implementation is an executable reference semantics and regression target. It is not designated as the trusted proof kernel. No claim is made that the current code can validate arbitrary theorem certificates.
