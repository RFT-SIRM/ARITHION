# Architecture overview

## Design objective

Arithion separates mathematical meaning from execution strategy. A source program is intended to elaborate into a typed canonical intermediate representation (IR). The same IR is intended to feed independent proof checking and execution backends. This is a target architecture, not a claim that all components exist.

## Architectural layers

1. **Surface language** — readable declarations, functions, modules, and theorem statements. Syntax remains independent of backend details.
2. **Mathematical type layer** — exact scalar domains and compositional algebraic structures with explicit law evidence.
3. **Typed IR** — explicit scalar domains, finite-index cardinalities, vector dimensions, matrix shapes, linear-map domains/codomains, and factor-preserving tensor types. Implemented operations include matrix adjoint, vector indexing, scalar scaling, map application/composition, tensor construction, tensor-map application/composition, and tensor-vector scaling.
4. **Verification layer** — a small certificate checker is planned but not implemented. Optimizers and code generators must not be trusted to assert theorems.
5. **Execution layer** — the current exact interpreter validates terms before evaluation. Approximate execution will be a distinct interpretation with explicit error semantics.

## Mathematical abstractions

The intended hierarchy includes semigroups, monoids, groups, semirings, rings, fields, modules, algebras, finite-dimensional vector spaces, linear maps, and tensor products.

Matrices are representations of finite-dimensional linear maps, not the foundational abstraction. Tensor products retain their factor spaces and share an explicit left-major basis convention with the Kronecker matrix implementation. The current prototype supports two ordinary vector factors; nested tensor spaces and coherence maps remain future work.

Recursive graphs, simplicial complexes, SU(2) connections, Schur complements, and block operators should be libraries built on the same typed foundations.

## Implemented boundary

The executable prototype currently supports exact Q and Q(i), Fin(n) for positive n, finite vectors, finite matrices and block matrices, matrix-backed linear maps, two-factor tensor vectors and tensor maps, a typed expression IR, algebraic law profiles, finite regression checkers, and type checking before exact evaluation.

No parser, generic dependent type system, recursive tensor-factor type tree, tensor associator/swap maps, optimizer, native compiler, proof kernel, or GPU backend is implemented yet.
