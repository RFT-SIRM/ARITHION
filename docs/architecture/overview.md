# Architecture overview

## Design objective

Arithion separates mathematical meaning from execution strategy. A source program is intended to elaborate into a typed canonical intermediate representation (IR). The same IR is intended to feed independent proof checking and execution backends. This is a target architecture, not a claim that all components exist.

## Architectural layers

1. **Surface language** — the v0.1 module grammar, immutable source AST, bounded parser, explicit import resolver, deterministic declaration dependency order, typed lowering to existing core IR, and structured diagnostics are implemented. Source elaboration remains Python code and has no formal preservation theorem.
2. **Mathematical type layer** — exact scalar domains and compositional algebraic structures with explicit law evidence.
3. **Typed IR** — explicit scalar domains, finite-index cardinalities, vector dimensions, matrix shapes, recursive tensor-factor trees, linear-map domains/codomains, a distinguished tensor-unit object, and structural isomorphism endpoints. Implemented operations include matrix adjoint, vector indexing, scalar scaling, map application/composition, tensor construction, tensor-map application/composition, tensor-vector scaling, associator/symmetry/unitor application, and structural-map composition.
4. **Verification layer** — the closed Q-equality kernel v0.1 and proof-object v1 remain immutable. A separate conditional Q-equality kernel v0.2, canonical proof-object v2 codec, and independently written Fraction-based v2 verifier are implemented and covered by adversarial and differential tests. The Lean `QEqualityContext` model proves soundness relative to the explicit assumption context. The Python checkers and wire-format readers remain in the executable trusted boundary; no assumption is proved or discharged by v0.2, and context consistency is not decided. Neither version certifies the general typed IR, Q(i), matrices, tensor coherence, or physical claims.
5. **Execution layer** — the exact interpreter validates terms before evaluation. A separate numerical layer provides exact rational intervals and a finite binary floating-point model with explicit formats and rounding modes. The approximate model is not silently coerced into the exact typed core. A conservative exact-scalar constant folder emits replayable local rewrite certificates; broader algebraic rewrites remain out of scope.

## Mathematical abstractions

The intended hierarchy includes semigroups, monoids, groups, semirings, rings, fields, modules, algebras, finite-dimensional vector spaces, linear maps, and recursively factored tensor products.

Matrices are representations of finite-dimensional linear maps, not the foundational abstraction. Tensor factors preserve their exact binary tree, while coordinate arrays use recursive left-major lexicographic order. The canonical associator is an explicit map between distinct type trees and has identity coordinates under this ordering. Symmetry is an explicit coordinate permutation. The tensor unit is a distinct object, and both unitors are explicit maps to the corresponding non-unit factor.

The finite prototype checks associator/symmetry inverses, pentagon, both hexagons, symmetry naturality, unitor inverses and naturality, and the triangle identity on exact finite examples. These checks are regression evidence, not a formal proof of universal coherence.

Finite graphs, simplicial complexes, finite groups, exact SU(2) connections, Schur complements, block operators, locality, boundary response, and recursive operator gluing are implemented as independent CPU libraries. Their Python tests provide finite exact evidence; they are not Lean formalizations or continuum physical models. GPU and distributed backends remain deferred until a measured workload justifies them.

## Implemented boundary

The executable prototype currently supports exact Q and Q(i), Fin(n) for positive n, finite vectors, finite matrices and block matrices, matrix-backed linear maps, recursive two-branch tensor trees, tensor Kronecker maps, a distinguished tensor unit, structural associator/symmetry/unitor maps, a typed expression IR, algebraic law profiles, finite regression checkers, and type checking before exact evaluation.

The typed term IR supports case-sensitive lexical variables, non-recursive local bindings, first-class structural function types, lambda abstractions, and call-by-value application. Closures capture exactly their free variables in immutable snapshots; runtime type checks validate closure captures and body result types. Recursion and function equality are excluded. Binding-free terms preserve serialization v1, binding terms use v2, and function terms use v3. Runtime closures are not serializable. The source frontend accepts an explicit source mapping, resolves direct imports without transitive re-export, rejects import/declaration cycles and namespace conflicts, lowers to existing core nodes, and checks declarations and the final term with `infer` before evaluation. It does not yet have a formal source-to-IR preservation proof. Generic dependent types, optimization, native compilation, and GPU backends remain unimplemented. The function core is Python-implemented and CI-tested; it is not covered by the Lean Q-equality proof.
