# Mathematical Libraries v0.1

**Status:** Executable finite implementations with exact regression evidence. The current library code is Python; no universal Lean formalization of these libraries is claimed.

## 1. Finite graphs

FiniteGraph represents a finite undirected simple graph with non-empty string vertices. The caller's vertex order is canonical and is used by all coordinate-based operations. Edges are undirected, normalized to that order, and duplicate edges and self-loops are rejected.

Implemented operations include adjacency, degree, connected components, shortest paths and graph distance, induced subgraphs, vertex boundary, exterior boundary, and the exact integer graph Laplacian D - A. is_local_matrix checks whether every nonzero off-diagonal matrix entry joins vertices at graph distance at most a declared non-negative radius.

These are exhaustive finite algorithms, not graph-theoretic theorems about infinite graphs.

## 2. Finite simplicial complexes

FiniteSimplicialComplex represents a finite abstract simplicial complex by its maximal non-empty simplices. Every face is generated explicitly; supplied maximal simplices must be incomparable under inclusion. A declared vertex order fixes the orientation and ordering of every simplex basis.

For each degree, SimplicialBoundary stores the integer boundary matrix, including the zero-row representation of the ordinary degree-zero boundary. It supports exact chain application and composition when basis endpoints match. boundary_squared_is_zero checks the finite chain identity ∂_(k-1) ∘ ∂_k = 0 in every degree at least two. The complex also exposes its f-vector, Euler characteristic, and 1-skeleton.

The chain identity is checked by exact integer matrix composition for the represented finite complex; it is not a theorem about all complexes, nor a homology computation.

## 3. Finite groups and SU(2)

FiniteGroup accepts a finite ordered carrier, an identity, and a binary operation. Construction exhaustively checks closure, both identity laws, associativity, and existence of two-sided inverses for every element. The multiplication table is cached. Cyclic groups and symmetric groups are supplied as examples; permutation multiplication is explicitly left after right.

SU2Element is a 2-by-2 matrix over exact Gaussian rationals of the form [[a, b], [-conj(b), conj(a)]]. Construction checks exact unitarity and determinant one. Multiplication and inverse remain exact. A finite subgroup can be supplied to FiniteGroup when its elements form a finite closed set; the center {I, -I} is a regression example. A dense or generated subgroup is not enumerated implicitly.

## 4. Finite gauge connections and ordered holonomy

GaugeConnection assigns one SU(2) link variable to every canonical graph edge. The stored edge orientation follows the graph's vertex order; reverse transport is the exact inverse. For a path v0, ..., vn, holonomy is the ordered product U(v0,v1) U(v1,v2) ... U(v(n-1),vn). The multiplication convention is left-to-right in traversal order and is tested with noncommuting SU(2) factors.

A gauge transformation assigns one group element g(v) to every vertex and transforms a stored link by U'(u,v) = g(u) U(u,v) g(v)^(-1). Path holonomy therefore has endpoint covariance H'(path) = g(v0) H(path) g(vn)^(-1); closed-loop holonomy transforms by conjugation. The implementation checks this identity on exact finite examples.

This is a finite graph connection model. No continuum gauge field, curvature limit, Yang–Mills equation, or physical claim is included.

## 5. Block operators and Schur reduction

BlockOperator supports rectangular operators with non-uniform positive row and column block partitions. Flattening preserves the declared block order. Composition requires exact equality of the inner block partitions and agrees with dense matrix multiplication.

inverse_exact uses exact Gauss–Jordan elimination over Q and Q(i) and verifies both inverse products. schur_complement partitions a square matrix into eliminated and retained coordinates and computes S = D - C A^(-1) B. It rejects a singular eliminated block and requires at least one retained coordinate.

LocalOperator binds a square matrix to a finite graph and rejects nonzero couplings beyond a declared graph-distance radius. Its boundary response eliminates the selected interior degrees of freedom by the Schur complement. This is a finite exact algebraic operation; no positivity, invertibility, or PDE well-posedness is inferred beyond the checked invertibility of the eliminated block.

## 6. Recursive operator gluing

OperatorPatch carries an ordered vertex set, a non-empty external boundary, and a square exact matrix in that order. GluingTree recursively combines patches. At every node, the declared shared set must equal the complete vertex overlap and must be external boundary in both children. Matrix contributions are added after identifying the shared degrees of freedom. Shared interface vertices become internal; all remaining child boundary vertices form the new boundary.

recursive_boundary_response assembles the tree and applies one exact Schur reduction to all internal vertices. The additive convention is deliberate: each patch supplies a contribution to the total quadratic operator. This is not a general categorical gluing theorem or a claim that arbitrary patch operators can be identified consistently.

## 7. Scope and verification boundary

All operations are CPU implementations over finite in-memory structures. The graph, simplicial, finite-group, SU(2), gauge, block-operator, Schur, locality, and gluing claims are covered by deterministic unit tests and a reproducible example. These are exact finite computations and runtime checks, not universal formal proofs. Existing Lean M0–M4 developments are unchanged; this specification does not claim that M5 Python libraries are Lean-verified.

GPU and distributed backends are not implemented. They remain deferred until a workload, semantics, and reproducible performance case justify them.
