# Arithion

**A language for verified computation.**

Arithion is an experimental programming-language and computing-system project. Its goal is to express mathematical structures once, preserve their meaning through a typed intermediate representation, check formal claims independently, and execute computations without silently changing exact mathematics into approximation.

The executable prototype supports exact rational and Gaussian-rational values, finite indices, dimension-checked vectors and matrices, matrix-backed linear maps, recursively factored tensor products, a distinguished tensor unit, structural tensor maps, typed expressions, exact evaluation, canonical version-1 serialization, and an initial independent proof checker for closed rational equalities.

## Project boundaries

- **Language design:** source-language direction and semantics are specified separately from implementation details.
- **Core infrastructure:** typed terms, type checking, exact domains, algebraic interfaces, finite indices, vectors, linear maps, recursive tensor values, Kronecker matrices, structural maps, evaluation, and serialization live under \`src/\`.
- **Proof checking:** \`proof_kernel.py\` checks a deliberately limited fragment of closed rational equalities. It is independent of the execution evaluator and does not yet prove abstract algebraic or tensor statements.
- **Mathematical examples:** SU(2), noncommutative groups and rings, semirings, block-matrix calculations, finite-dimensional linear maps, and recursive tensor products are examples of the general core, not special cases built into the language.

## Current status

This is the bootstrap stage. The repository contains an executable semantic prototype, not yet a complete parser, compiler, or production runtime. The Python proof checker is a small trusted component, not a machine-verified kernel. An accepted proof is labeled KERNEL-CHECKED (Q-EQUALITY v0.1); the checker implementation and Python integer/gcd semantics remain in the trusted computing base.

Algebraic operations are separated from their law declarations. Built-in field laws are marked ASSUMED; finite regression checks are marked FINITE_TESTED. Neither label means that Arithion has formally proved the corresponding universal laws.

Tensor factor trees are preserved in types and runtime values. The tensor unit is distinct from an arbitrary one-dimensional vector space. The pentagon, hexagons, naturality, and triangle identity are finite exact checks, not universal formal proofs.

Canonical serialization v1 is data interchange, not a proof certificate. See \`spec/serialization-v1.md\`. The rational proof-kernel fragment is specified separately in \`spec/proof-kernel-v0.1.md\`.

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

- \`spec/\` — language, core semantic, serialization, and proof-kernel specifications.
- \`docs/\` — architecture, trust boundaries, research provenance, and design decisions.
- \`src/arithion/\` — executable reference core.
- \`examples/\` — exact mathematical examples.
- \`tests/\` — regression and semantic tests.

The initial finite-dimensional layer uses positive dimensions and exact scalar domains Q and Q(i). Empty finite sets, dual-space structures, and a machine-verified checker remain future work. The Q-equality proof-object wire format v1 is implemented, but its Python checker remains in the trusted computing base.

The implementation and the specification are deliberately separate: changing an implementation detail must not silently redefine the language. See \`docs/NEXT_SESSION.md\` for the next planned milestone.

The Q-equality proof-object format is separate from core data serialization. It carries the declared proposition, proof tree, exact kernel identifier, and a SHA-256 integrity digest; verification always reruns the named checker. The digest is not a signature. See spec/proof-object-v1.md.
