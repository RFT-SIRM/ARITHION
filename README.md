# Arithion

**A language for verified computation.**

Arithion is an experimental programming-language and computing-system project. Its goal is to express mathematical structures once, preserve their meaning through a typed intermediate representation, check formal claims independently, and execute computations without silently changing exact mathematics into approximation.

The design starts with a small semantic core rather than a large syntax or a collection of domain-specific features. The first executable prototype supports exact rational and Gaussian-rational values, dimension-checked matrices, typed expressions, and exact evaluation.

## Project boundaries

- **Language design:** the source-language direction and its semantics are specified separately from implementation details.
- **Core infrastructure:** typed terms, type checking, exact domains, and evaluation live under `src/`.
- **Verification:** tests check type rejection, exact arithmetic, matrix identities, and representation-preserving transformations.
- **Mathematical examples:** SU(2) and block-matrix calculations are examples of the general core, not special cases built into the language.

## Current status

This is the bootstrap stage. The repository contains an executable semantic prototype, not yet a complete parser, compiler, proof assistant, or production runtime. In particular, successful exact evaluation of a finite example is not presented as a general theorem prover or a proof of a physical model.

## Run

Python 3.11 or newer is required. The core has no third-party runtime dependencies.

```bash
python -m unittest discover -s tests -v
python examples/su2_exact.py
python examples/block_flattening.py
```

## Repository map

- `spec/` — language and core semantic specification.
- `docs/` — architecture, trust boundaries, and design decisions.
- `src/arithion/` — executable reference core.
- `examples/` — exact mathematical examples using only public core interfaces.
- `tests/` — regression and semantic tests.

The implementation and the specification are deliberately separate: changing an implementation detail must not silently redefine the language.
