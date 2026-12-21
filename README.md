# Arithion

**A language for verified computation.**

Arithion is an experimental programming-language and computing-system project. Its goal is to express mathematical structures once, preserve their meaning through a typed intermediate representation, check formal claims independently, and execute computations without silently changing exact mathematics into approximation.

The executable prototype supports exact rational and Gaussian-rational values, cardinality-aware finite indices, dimension-checked vectors and matrices, matrix-backed linear maps, recursively factored tensor products, a distinguished tensor unit, structural associator/symmetry/unitor maps, typed expressions, and exact evaluation.

## Project boundaries

- **Language design:** source-language direction and semantics are specified separately from implementation details.
- **Core infrastructure:** typed terms, type checking, exact domains, algebraic interfaces, finite indices, vectors, linear maps, recursive tensor values, Kronecker matrices, structural maps, and evaluation live under src/.
- **Verification:** tests check type rejection, exact arithmetic, matrix identities, algebraic operation models, finite-index consistency, tensor basis order, recursive composition, associator/symmetry/unitor inverses, naturality, and finite coherence diagrams.
- **Mathematical examples:** SU(2), noncommutative groups and rings, semirings, block-matrix calculations, finite-dimensional linear maps, and recursive tensor products are examples of the general core, not special cases built into the language.

## Current status

This is the bootstrap stage. The repository contains an executable semantic prototype, not yet a complete parser, compiler, proof assistant, or production runtime. Successful exact evaluation of finite examples is not presented as a general theorem prover or as a proof of a physical model.

Algebraic operations are separated from their law declarations. Built-in field laws are marked ASSUMED; finite regression checks are marked FINITE_TESTED. Neither label means that Arithion has formally proved the corresponding universal laws.

Tensor factor trees are preserved in types and runtime values. The tensor unit is a distinct object, not a synonym for an arbitrary one-dimensional vector space. The canonical associator, symmetry, and left/right unitors are explicit structural maps. The pentagon, both hexagons, swap naturality, unitor naturality, and triangle identity are checked on finite exact examples only. A proof kernel and proof certificates remain future work.

## Run

Python 3.11 or newer is required. The core has no third-party runtime dependencies.

    make check

The individual examples are:

    python examples/su2_exact.py
    python examples/block_flattening.py
    python examples/linear_maps.py
    python examples/tensor_products.py
    python examples/tensor_coherence.py
    python examples/tensor_unit.py

## Repository map

- spec/ — language and core semantic specifications.
- docs/ — architecture, trust boundaries, research provenance, and design decisions.
- src/arithion/ — executable reference core.
- examples/ — exact mathematical examples using public core interfaces.
- tests/ — regression and semantic tests.

The initial finite-dimensional layer uses positive dimensions and exact scalar domains Q and Q(i). Empty finite sets, dual-space structures, a proof kernel, and proof certificates remain future work.

The implementation and the specification are deliberately separate: changing an implementation detail must not silently redefine the language. See docs/NEXT_SESSION.md for the next planned milestone.

See the documentation index, especially docs/architecture/overview.md, docs/architecture/trust-boundary.md, and spec/core-v0.1.md.
