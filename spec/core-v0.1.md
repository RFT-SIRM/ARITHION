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
| LinearMap(V,W) | Finite-dimensional linear map | Implemented for ordinary vector types over the same field |
| TensorUnit(T) | Distinguished one-dimensional tensor unit object over T | Implemented for Q and Q(i) |
| TensorVector(V,W) | Coordinate value retaining recursive factors V and W | Implemented recursively |
| TensorLinearMap(A,B) | Tensor of recursively factored linear maps | Implemented recursively |
| TensorSpaceMap(V,W) | Structural isomorphism between tensor-space objects | Implemented for associator, symmetry, and unitors |
| Nat, Int, Real, Complex | Further scalar domains | Not implemented |
| Product, Sum, Function | Structured types | Not implemented |

All finite dimensions are positive. Tensor leaves are ordinary VectorType values over Q or Q(i), or the distinguished TensorUnitType; internal nodes preserve exact binary parenthesization.

TensorUnitType(T) is not interchangeable with VectorType(1,T). Both have dimension one, but only the former is the designated tensor unit object and carries the canonical unit basis value 1.

## 3. Finite indices and vectors

A value FiniteIndex(i,n) inhabits Fin(n) exactly when n > 0 and 0 <= i < n. VectorIndex(v,i) requires a vector Vector(n,T) and an index Fin(n); cardinality equality is checked statically.

A vector is an immutable, non-empty sequence. Its entries must share one concrete scalar carrier. The typed constant checker also verifies that each entry belongs to the declared scalar type T. Addition and subtraction are componentwise; scalar multiplication requires a scalar from the same field.

## 4. Linear maps

A map A : Vector(m,T) -> Vector(n,T) is represented by an n-by-m matrix. Matrix columns are images of domain basis vectors. Applying A computes exact matrix-vector multiplication.

Composition order is fixed: ComposeLinearMaps(A,B) means A after B, so B acts first. The matrix is A.matrix @ B.matrix. The codomain of B must equal the domain of A. Identity maps use the identity matrix over the supplied scalar field.

## 5. Tensor products

### 5.1 Recursive factor types

For vector-space objects V and W, each of which may be an ordinary vector type, a tensor unit, or a recursively factored tensor type, TensorVectorType(V,W) represents V tensor W. The type retains both subtrees. It is not interchangeable with a flat VectorType of the same total dimension, or with a differently parenthesized tree.

For maps A and B, each of which may itself be a tensor map, TensorLinearMapType(A,B) retains both component map trees. Its domain is the tensor of the component domains, and its codomain is the tensor of the component codomains. Every leaf must use the same exact scalar field.

Runtime TensorVector values use the same recursive binary tree. Every internal node records its left and right factor shape. A value may represent an arbitrary tensor, not only a simple tensor.

### 5.2 Basis order and coordinates

The basis order is recursively left-major lexicographic. At a binary node with left dimension m and right dimension n, a pair (i,j) is assigned flat coordinate

    index(i,j) = i*n + j

Applying this rule recursively gives lexicographic order on the full sequence of leaves.

For vectors v and w, the simple tensor is represented by

    (v tensor w)[i*n+j] = v[i] * w[j]

For nested factors the same rule is applied at each tree node. The exact tree is preserved separately from the flattened coordinate array.

### 5.3 Kronecker matrices

For maps A : V -> V' and B : W -> W', the matrix of A tensor B is the Kronecker product with matching left-major row and column order:

    (A tensor B)[(i,k),(j,l)] = A[i,j] * B[k,l]

Rows use i*dim(W')+k; columns use j*dim(W)+l. The same convention is used recursively for nested tensor maps. Consequently, on simple tensors,

    (A tensor B)(v tensor w) = (Av) tensor (Bw)

Tensor-map composition is factorwise:

    (A tensor B) o (C tensor D) = (A o C) tensor (B o D)

provided the corresponding factor domains and codomains match as trees. Recursive identity maps are built from identities at every leaf.

### 5.4 Structural isomorphisms

The canonical associator has type

    alpha(V,W,X) : (V tensor W) tensor X -> V tensor (W tensor X)

Under the recursive left-major leaf ordering, both parenthesizations enumerate the same ordered leaf tuples. The associator therefore has the identity coordinate permutation, while its domain and codomain types retain distinct binary trees. This is an explicit structural map, not a claim that the two type trees are definitionally equal.

The symmetry has type

    c(V,W) : V tensor W -> W tensor V

and maps pair coordinate (i,j) to (j,i). Its matrix is the corresponding exact permutation matrix. Associator and symmetry have explicit inverses.

### 5.5 Tensor unit and unitors

For each supported scalar field T, TensorUnitType(T) is a distinguished one-dimensional object with canonical basis value 1. Its runtime representation is TensorUnitValue(1), separate from an ordinary vector with one coordinate. Tensoring the unit with V retains a TensorVectorType node whose unit factor is explicit.

The left and right unitors are

    lambda_V : I tensor V -> V
    rho_V    : V tensor I -> V

With the selected left-major order and unit basis index zero, both have identity coordinate arrays. They remain explicit maps because their source trees contain the designated unit object and their codomain is V; the equal coordinate array does not collapse their types.

The unitors have inverses. Their finite naturality checks are

    lambda_W o (id_I tensor f) = f o lambda_V
    rho_W o (f tensor id_I) = f o rho_V

for concrete finite linear maps f : V -> W.

The triangle identity checked by the implementation is

    (rho_A tensor id_B) = (id_A tensor lambda_B) o alpha_(A,I,B)

with both sides represented as exact structural basis maps. The unitor of the unit itself is also checked.

### 5.6 Coherence checks and evidence

The regression suite compares both paths of the pentagon and both hexagon diagrams as exact finite basis permutations. It also checks swap naturality, associator and symmetry inverses, left and right unitor inverses and naturality, and the triangle identity. Tests include a nontrivial one-dimensional-vector-versus-unit rejection and exact Q/Q(i) unit bases.

These are finite executable checks (FINITE_TESTED). They are not formal proofs of the universal pentagon, hexagon, naturality, or triangle laws, a universal tensor-product property, or a general symmetric-monoidal-category theorem. The repository has a separate closed-Q-equality proof kernel and Lean formalization, but neither accepts tensor-coherence propositions; these tensor results therefore remain FINITE_TESTED.

## 6. Matrices and adjoints

Matrix multiplication preserves factor order. If A has type Matrix(m,k,T) and B has type Matrix(k,n,T), then A*B has type Matrix(m,n,T). Trace requires a square matrix. Adjoint conjugates entries and transposes, changing Matrix(m,n,T) to Matrix(n,m,T).

Block flattening and block trace are exercised on concrete finite examples. Universal claims require separate proofs.

## 7. Error behavior

Ill-typed terms raise TypeCheckError before evaluation. Invalid indices, dimensions, map composition domains, tensor-factor trees, matrix shapes, and division by zero raise explicit exceptions. Exact arithmetic never silently falls back to floating point.

## 8. Excluded from v0.1

Zero-dimensional spaces, inner products, dual-space conventions, general modules over arbitrary rings, user-defined scalar fields in the expression checker, source parser, compiler, and optimizer are not part of Core Semantics v0.1. The closed-Q-equality proof kernel and proof-object verifier are implemented as a separate subsystem with their own specifications and Lean formalization; they are not expression constructors in this core IR.
