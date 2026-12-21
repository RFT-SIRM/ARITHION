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
| TensorVector(V,W) | A coordinate vector in V tensor W retaining both factors | Implemented for two ordinary vector factors |
| TensorLinearMap(A,B) | The tensor map A tensor B retaining both component maps | Implemented for two ordinary linear-map factors |
| Nat, Int, Real, Complex | Further scalar domains | Not implemented |
| Product, Sum, Function | Structured types | Not implemented |

All finite dimensions are currently positive. Empty finite sets and zero-dimensional vector spaces are deferred. Tensor factors in this version are ordinary VectorType values; nested tensor type trees are not yet supported.

## 3. Finite indices and vectors

A value FiniteIndex(i,n) inhabits Fin(n) exactly when n > 0 and 0 <= i < n. VectorIndex(v,i) requires a vector Vector(n,T) and an index Fin(n); cardinality equality is checked statically.

A vector is an immutable, non-empty sequence. Its entries must share one concrete scalar carrier. The typed constant checker also verifies that each entry belongs to the declared scalar type T. Addition and subtraction are componentwise; scalar multiplication requires a scalar from the same field.

## 4. Linear maps

A map A : Vector(m,T) -> Vector(n,T) is represented by an n-by-m matrix. Matrix columns are images of domain basis vectors. Applying A computes exact matrix-vector multiplication.

Composition order is fixed: ComposeLinearMaps(A,B) means A after B, so B acts first. The matrix is A.matrix @ B.matrix. The codomain of B must equal the domain of A. Identity maps use the identity matrix over the supplied scalar field.

## 5. Tensor products

### 5.1 Factor-preserving types

For vector types V = Vector(m,T) and W = Vector(n,T), TensorVectorType(V,W) represents V tensor W. The type stores V and W separately; it is not interchangeable with a bare VectorType(m*n,T), nor with TensorVectorType(W,V), even when the total dimensions coincide.

For maps A : V -> V' and B : W -> W', TensorLinearMapType(A,B) represents A tensor B. Its domain is TensorVectorType(V,W) and its codomain is TensorVectorType(V',W'). Both component maps must use the same scalar field.

The present implementation supports two ordinary vector-space factors. It does not yet support recursive or nested tensor factors, associator maps, swap maps, unit objects, or a general monoidal-category interface.

### 5.2 Basis order and coordinates

The basis order is left-major lexicographic. A pair (i,j), where 0 <= i < m and 0 <= j < n, is assigned flat coordinate

    index(i,j) = i*n + j

For vectors v = (v_0,...,v_{m-1}) and w = (w_0,...,w_{n-1}), the simple tensor is represented by

    (v tensor w)[i*n+j] = v[i] * w[j]

A TensorVector stores all m*n coordinates and the two factor dimensions. It may represent an arbitrary element of V tensor W, not only a simple tensor.

### 5.3 Kronecker matrix convention

For A : V -> V' and B : W -> W', the matrix of A tensor B is the Kronecker product with the matching row and column order:

    (A tensor B)[(i,k),(j,l)] = A[i,j] * B[k,l]

Rows use the left-major index i*dim(W')+k; columns use j*dim(W)+l. Consequently,

    (A tensor B)(v tensor w) = (Av) tensor (Bw)

The typed IR provides TensorProductVectors, TensorProductMaps, ApplyTensorMap, ComposeTensorMaps, and ScaleTensorVector. Tensor-map composition is factorwise:

    (A tensor B) o (C tensor D) = (A o C) tensor (B o D)

provided the corresponding factor domains and codomains match. The tensor identity is I_V tensor I_W.

### 5.4 Evidence boundary

The implementation uses exact Q and Q(i) arithmetic. The regression suite checks basis order, Kronecker entries, application to simple and arbitrary tensor vectors, identities, factorwise composition, and type rejection. These are finite executable checks, not universal proofs of tensor-product laws.

## 6. Matrices and adjoints

Matrix multiplication preserves factor order. If A has type Matrix(m,k,T) and B has type Matrix(k,n,T), then A*B has type Matrix(m,n,T). Trace requires a square matrix. Adjoint conjugates entries and transposes, changing Matrix(m,n,T) to Matrix(n,m,T).

Block flattening and block trace are exercised on concrete finite examples. Universal claims require separate proofs.

## 7. Error behavior

Ill-typed terms raise TypeCheckError before evaluation. Invalid indices, dimensions, map composition domains, tensor factor mismatches, matrix shapes, and division by zero raise explicit exceptions. Exact arithmetic never silently falls back to floating point.

## 8. Excluded from v0.1

Nested tensor factor trees, canonical associator and swap maps, tensor unit objects, inner products, dual-space conventions, zero-dimensional spaces, general modules over arbitrary rings, user-defined scalar fields in the expression checker, parser, compiler, optimizer, and trusted proof-certificate checker are not part of this implementation.
