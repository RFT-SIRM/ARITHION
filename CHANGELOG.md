# Changelog

## [Unreleased]

## [0.3.0] — 2026-12-25

### Added

- Typed exact division over Q and Q(i), with zero-denominator rejection.
- Bounded integer powers over Q and Q(i), using exact exponentiation by squaring.
- Canonical term serialization v4 for the new scalar-operation nodes while retaining v1-v3 decoding compatibility.

### Semantics and verification

- Integer exponents are exact built-in integers with absolute value at most 64; booleans and floats are rejected.
- Nonzero scalar to power zero returns the exact multiplicative identity; 0^0 is rejected; zero to a negative power raises ZeroDivisionError.
- New operations are part of the typed core AST. The bounded source-language parser/compiler and Lean proof kernel are not extended by this change.


## [0.2.1] — 2026-12-23

This patch release establishes Apache License 2.0 for the ARITHION source code and accompanying project documentation. It does not change mathematical or runtime behavior.

### Added

- The complete Apache License, Version 2.0, in the repository root.
- A project NOTICE file identifying the copyright holder.
- An Apache-2.0 license badge and a clear licensing statement in the README.

### Packaging and archive metadata

- Python package metadata now declares the SPDX expression `Apache-2.0` and includes both `LICENSE` and `NOTICE` in source and binary distributions.
- `CITATION.cff` and `.zenodo.json` identify the v0.2.1 snapshot as Apache-2.0.
- The release version is incremented to v0.2.1; earlier archived release records are preserved as historical snapshots.

### Verification boundary

No source implementation, Lean formalization, mathematical specification, or test behavior is changed by this licensing release.

All notable software releases are documented here. The version number follows semantic-versioning notation; release tags identify the exact archived source snapshot.

## [0.2.0] — 2026-12-23

This release completes the documented M0–M5 implementation scope and supersedes the initial v0.1.0 foundation release.

### Added

- Exact rational intervals with conservative interval arithmetic.
- An explicit finite binary floating-point model with selectable rounding modes, subnormal values, gradual underflow, and explicit overflow behavior.
- Certified exact constant folding for the supported closed rational and Gaussian-rational addition/multiplication fragment, with path-based rewrite certificates and an independent replay verifier.
- Separate benchmark workloads for exact rational, interval, and binary floating-point arithmetic.
- Finite graph and simplicial-complex libraries, including exact graph Laplacians and integer boundary operators.
- Exhaustively validated finite groups, exact SU(2) matrices, graph gauge connections, ordered path holonomy, and finite gauge-covariance checks.
- Non-uniform block operators, exact Q/Q(i) matrix inversion, Schur complements, graph-local operators, boundary response, and recursive additive operator gluing.
- Zenodo and GitHub citation metadata for the v0.2.0 release.

### Hardened

- Structural tensor maps now reject Boolean and non-integer indices and snapshot mutable index sequences.
- Law profiles, simplicial boundaries, operator patches, and gluing trees snapshot mutable caller-owned sequences before retaining them.

### Verification

- Python 3.11 and Python 3.13 CI matrix.
- 433 unit tests on each supported CI runtime.
- Python source/example compilation and eleven exact executable examples.
- Lean 4.33.1 build, generated certificate and parser/lexer fixture checks, and AxiomAudit.

### Verification boundaries

The Lean results concern the explicitly defined formal models and stated premises; the full Python parser/compiler/runtime is not claimed to be universally refined by those models. Rational field laws remain ASSUMED. Tensor coherence and the M5 mathematical libraries are supported by exact finite regression evidence, not universal Lean theorems. The finite binary model is not a claim of full IEEE 754 conformance. M5 is CPU-only and finite; GPU, distributed, and continuum backends are outside this release.

## [0.1.0] — 2026-12-22

Initial formal-computing foundation: exact Q and Q(i) core, finite-dimensional linear algebra, recursive tensor structures, typed source language, deterministic module compiler, resolver certificates, rational-equality proof kernels v0.1 and v0.2, independent proof-object verification, and selected Lean 4 formalizations.
