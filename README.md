# Arithion

**A language for verified computation.**

Arithion is an experimental programming-language and computing-system project. Its goal is to express mathematical structures once, preserve their meaning through a typed intermediate representation, check formal claims independently, and execute computations without silently changing exact mathematics into approximation.

The design starts with a small semantic core rather than a large syntax or a collection of domain-specific features. The first executable prototype supports exact rational and Gaussian-rational values, dimension-checked matrices, typed expressions, and exact evaluation.

## Project boundaries

- **Language design:** source-language direction and semantics are specified separately from implementation details.
- **Core infrastructure:** typed terms, type checking, exact domains, algebraic interfaces, and evaluation live under src/.
- **Verification:** tests check type rejection, exact arithmetic, matrix identities, algebraic operation models, and representation-preserving transformations.
- **Mathematical examples:** SU(2), noncommutative groups and rings, semirings, and block-matrix calculations are examples of the general core, not special cases built into the language.

## Current status

This is the bootstrap stage. The repository contains an executable semantic prototype, not yet a complete parser, compiler, proof assistant, or production runtime. Successful exact evaluation of a finite example is not presented as a general theorem prover or as a proof of a physical model.

Algebraic operations are separated from their law declarations. Built-in field laws are marked ASSUMED; finite regression checks are marked FINITE_TESTED. Neither label means that Arithion has formally proved the corresponding universal laws.

## Run

Python 3.11 or newer is required. The core has no third-party runtime dependencies.

    python -m unittest discover -s tests -v
    python examples/su2_exact.py
    python examples/block_flattening.py

## Repository map

- spec/ — language and core semantic specifications.
- docs/ — architecture, trust boundaries, research provenance, and design decisions.
- src/arithion/ — executable reference core.
- examples/ — exact mathematical examples using public core interfaces.
- tests/ — regression and semantic tests.

The implementation and the specification are deliberately separate: changing an implementation detail must not silently redefine the language.

See the [documentation index](docs/README.md), especially the [architecture overview](docs/architecture/overview.md), the [trust boundary](docs/architecture/trust-boundary.md), and the [algebraic-structures specification](spec/algebraic-structures-v0.1.md).
