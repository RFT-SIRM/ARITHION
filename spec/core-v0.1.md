# Arithion Core Semantics v0.1

**Status:** Bootstrap specification. The implemented subset is described below; planned features are not implied to exist.

## 1. Semantic principles

1. Every expression has one explicit type.
2. Type checking precedes evaluation.
3. Scalar domains are distinct; there is no implicit coercion between Q and Q(i).
4. Finite dimensions and index cardinalities are part of types.
5. Multiplication is not assumed commutative.
6. Exact and approximate arithmetic are distinct semantic domains.
7. Evaluating a closed finite term does not prove a universally quantified statement.

## 2. Implemented types

| Type | Meaning | Status |
|---|---|---|
| Bool | Boolean truth values | Implemented |
| Rat | Exact rational field Q | Implemented |
| GaussianRat | Exact field Q(i) | Implemented |
| Fin(n) | Zero-based finite index set {0,...,n-1} | Implemented for n > 0 |
| Vector(n,T) | Length-n vector over T | Implemented for Q and Q(i) |
| Matrix(m,n,T) | m-by-n matrix over T | Implemented for Q and Q(i) |
| LinearMap(V,W) | Finite-dimensional linear map | Implemented for vector types over the same scalar field |
| Nat, Int, Real, Complex | Further scalar domains | Not implemented |
| Product, Sum, Function | Structured types | Not implemented |

All dimensions are currently positive. Empty finite sets and zero-dimensional vector spaces are deferred.

## 3. Finite indices and vectors

A value FiniteIndex(i,n) inhabits Fin(n) exactly when n > 0 and 0 <= i < n. VectorIndex(v,i) requires a vector Vector(n,T) and an index Fin(n); cardinality equality is checked statically.

A vector is an immutable, non-empty sequence. Its entries must share one concrete scalar carrier. The typed constant checker also verifies that each entry belongs to the declared scalar type T. Addition and subtraction are componentwise; scalar multiplication requires a scalar from the same field.

## 4. Linear maps

A map A : Vector(m,T) -> Vector(n,T) is represented by an n-by-m matrix. Matrix columns are images of domain basis vectors. Applying A computes exact matrix-vector multiplication.

Composition order is fixed: ComposeLinearMaps(A,B) means A after B, so B acts first. The matrix is A.matrix @ B.matrix. The codomain of B must equal the domain of A. Identity maps use the identity matrix over the supplied scalar field.

The typed IR includes VectorIndex, ScaleVector, ApplyLinearMap, and ComposeLinearMaps. The checker validates dimensions, index cardinalities, and scalar domains before evaluation.

The runtime uses exact Q and Q(i) values. Linear-map and vector identities covered by tests are finite regression checks only; they do not establish universal vector-space axioms or prove arbitrary user-supplied operations linear.

## 5. Matrices and adjoints

Matrix multiplication preserves factor order. If A has type Matrix(m,k,T) and B has type Matrix(k,n,T), then A*B has type Matrix(m,n,T). Trace requires a square matrix. Adjoint conjugates entries and transposes, changing Matrix(m,n,T) to Matrix(n,m,T).

Block flattening and block trace are exercised on concrete finite examples. Universal claims require separate proofs.

## 6. Error behavior

Ill-typed terms raise TypeCheckError before evaluation. Invalid indices, dimensions, map composition domains, matrix shapes, and division by zero raise explicit exceptions. Exact arithmetic never silently falls back to floating point.

## 7. Excluded from v0.1

Tensor products, inner products, dual-space conventions, zero-dimensional spaces, general modules over arbitrary rings, user-defined scalar fields in the expression checker, parser, compiler, optimizer, and trusted proof-certificate checker are not part of this implementation.
