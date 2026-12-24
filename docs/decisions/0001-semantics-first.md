# Decision 0001: semantics before syntax

- **Status:** Accepted for bootstrap.
- **Date:** 2026-12-21.

## Context

The motivating research repositories contain mathematical definitions, formal proofs, exact certificates, numerical experiments, and backend code. Re-implementing the same object independently in each environment creates opportunities for semantic drift. Starting with a large surface syntax would hide this central problem.

## Decision

The first milestone is an executable, typed mathematical core. It will define explicit scalar domains, dimensioned matrices, typed terms, type checking, and exact interpretation before adding a parser or optimizing compiler.

The specification is stored separately from implementation. The first concrete examples exercise general mechanisms: exact arithmetic, a matrix representation of SU(2), and block-matrix flattening.

## Consequences

- The bootstrap is smaller and easier to audit.
- The prototype is not yet a complete programming language.
- The design can be tested against exact calculations before committing to a parser or backend ABI.
- Python is used only as an executable reference implementation at this stage; the final implementation language and proof-kernel technology remain open decisions.
