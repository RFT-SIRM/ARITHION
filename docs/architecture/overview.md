# Architecture overview

## Design objective

Arithion separates mathematical meaning from execution strategy. A source program is intended to elaborate into a typed, canonical intermediate representation (IR). The same IR is the input to independent checking and to one or more execution backends.

    Source language
          |
          v
    Parser + elaborator
          |
          v
    Typed canonical IR ----------------------+
          |                                   |
          v                                   v
    Proof/certificate checker             Optimizer
                                              |
                                              v
                                      CPU / GPU / distributed

This diagram is a target architecture, not a claim that all components already exist. The current repository implements a small expression-level IR, its type checker, and an exact interpreter.

## Architectural layers

1. **Surface language** — readable declarations, functions, modules, and theorem statements. Syntax must remain independent of backend-specific details.
2. **Mathematical type layer** — explicit scalar domains and compositional algebraic signatures. The implemented layer distinguishes semigroups, monoids, groups, abelian groups, commutative monoids, semirings, rings, and fields. Law evidence is separate from executable operations. Finite tests are not universal proofs.
3. **Typed IR** — explicit types and dimensions; no implicit coercion from exact to approximate values; operations carry enough domain information for validation. The current core includes matrix adjoint as a typed operation.
4. **Verification layer** — a small checker will validate proof objects and certificates. It is not implemented yet. The long-term trusted base should not include optimizers or code generators.
5. **Execution layer** — interpreters and optimizing backends should preserve the semantics of the IR. Floating-point or interval execution is a distinct interpretation, never an invisible replacement for exact arithmetic.

## Mathematical abstractions

The core should express algebraic laws through explicit interfaces with stated assumptions. It must not assume commutativity for multiplication unless the relevant structure provides it. The intended hierarchy includes semigroups, monoids, groups, semirings, rings, fields, modules, algebras, and finite-dimensional linear maps.

Matrices are not the foundational abstraction: they are finite linear maps over a specified scalar domain. Recursive graphs, simplicial complexes, SU(2) connections, Schur complements, and block operators are libraries built on the same typed foundations.

## First implementation boundary

The executable prototype currently supports:

- exact rationals Q;
- exact Gaussian rationals Q(i);
- finite matrices with checked dimensions;
- a small expression IR: Const, Add, Mul, Equal, Trace, Conjugate, and Adjoint;
- compositional algebraic signatures and explicit law profiles;
- finite-sample regression checkers marked FINITE_TESTED;
- type checking before exact interpretation.

No parser, generic dependent type system, optimizer, native compiler, proof kernel, or GPU backend is implemented yet.
