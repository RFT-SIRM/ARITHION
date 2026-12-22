# Architecture overview

## Design objective

Arithion separates mathematical meaning from execution strategy. A source program is intended to elaborate into a typed canonical intermediate representation (IR). The same IR is intended to feed independent proof checking and execution backends. This is a target architecture, not a claim that all components exist.

## Architectural layers

1. **Surface language** — v0.1 module grammar, immutable source AST, bounded parser, exact rational literals, and structured source diagnostics are implemented. Import paths are parsed but not resolved; source expressions are not yet elaborated into core IR.
2. **Mathematical type layer** — exact scalar domains and compositional algebraic structures with explicit law evidence.
3. **Typed IR** — scalar domains, finite-index cardinalities, vector dimensions, matrix shapes, recursive tensor trees, linear-map endpoints, tensor unit, and structural isomorphisms. Implemented operations include matrix adjoint, vector indexing, scalar scaling, map application/composition, tensor construction and application, associator/symmetry/unitor application, and structural-map composition.
4. **Verification layer** — closed Q-equality kernel v0.1, canonical proof-object v1 reader, independent Fraction-based audit verifier, and Lean 4 formalization. Lean proves soundness of the specified Q-equality rules and selected rational-pair correspondences. Python checkers and wire-format readers remain executable trusted code.
5. **Execution layer** — the exact interpreter validates typed terms before evaluation. Approximate execution will be a distinct interpretation with explicit error semantics.

## Implemented boundary

The executable prototype supports exact Q and Q(i), finite vectors and matrices, block matrices, linear maps, recursive tensor trees, the distinguished tensor unit, structural tensor maps, algebraic law profiles, finite regression checkers, and type checking before evaluation.

The typed term IR supports lexical variables, non-recursive local bindings, first-class structural function types, lambda abstractions, and call-by-value application. Closures capture their free variables in immutable snapshots; runtime type checks validate closure captures and body result types. Recursion and function equality are excluded. Binding-free terms preserve serialization v1, binding terms use v2, and function terms use v3. Runtime closures are not serializable.

The source parser is syntactic only. It does not resolve imports, load source files, type-check declarations, lower source expressions, or execute source modules. Generic dependent types, optimization, native compilation, and GPU backends remain unimplemented. The function core is Python-implemented and is not covered by the Lean Q-equality proof.
