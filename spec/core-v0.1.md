# Arithion Core Semantics v0.1

**Status:** Bootstrap specification. Implemented subset only.

## 1. Semantic principles

1. A term has one explicit type.
2. Type checking precedes evaluation.
3. Scalar domains are distinct. There is no implicit coercion between Q and Q(i).
4. Matrix dimensions are part of the type.
5. Multiplication is not assumed commutative.
6. Exact arithmetic and approximate arithmetic are distinct semantic domains.
7. Evaluation of a closed finite term is not, by itself, a proof of a universally quantified statement.

## 2. Initial types

| Type | Meaning | Implemented |
|---|---|---:|
| Bool | Boolean truth values | Yes |
| Rat | Exact rational field Q | Yes |
| GaussianRat | Exact field Q(i) | Yes |
| Matrix(m,n,T) | m by n matrix over scalar T | Yes, for Rat or GaussianRat |
| Nat, Int | Natural and integer domains | No |
| Real, Complex | Exact or approximate models | No; meanings must be explicit |
| Vector, Product, Sum, Function | Structured types | No |
| Algebraic interfaces | Semigroup, monoid, group, abelian group, semiring, ring, field | Limited executable signatures and law profiles; proof witnesses are not implemented |

## 3. Initial terms

Implemented expression nodes: Const, Add, Mul, Equal, Trace, Conjugate, and Adjoint.

The type checker rejects mismatched operands. Addition is defined for equal scalar types and equal matrix types. Matrix multiplication requires compatible inner dimensions. Trace requires a square matrix. Conjugate is defined for GaussianRat and matrices over GaussianRat. Adjoint is defined for matrices over either current scalar domain and changes Matrix(m,n,T) to Matrix(n,m,T).

For matrices, Matrix(m,k,T) * Matrix(k,n,T) has type Matrix(m,n,T). Multiplication order is preserved; no commutativity rule is implied.

## 4. Exact domains and matrices

Rat is represented by exact fractions. GaussianRat is represented by pairs (a,b) denoting a+bi, with i²=-1. Matrix multiplication uses the ordered sum C[i,j] = sum_k A[i,k] * B[k,j]. The adjoint conjugates each scalar and transposes the matrix.

A block matrix can be flattened by concatenating block rows and local rows. Tests exercise flatten(A *block B) = flatten(A) * flatten(B), and blockTrace(A) = trace(flatten(A)), for specific finite matrices only. Universal theorems require separate proofs.

## 5. Error behavior

Ill-typed terms raise TypeCheckError before evaluation. Invalid matrix shapes and division by zero raise explicit exceptions. Exact arithmetic never silently falls back to floating point.

## 6. Planned extensions

- Modules, functions, lexical scopes, and a parser.
- Proof-backed law witnesses and a minimal certificate checker.
- Dependent dimensions and finite index types.
- Interval and floating-point domains with explicit error semantics.
- Recursive graphs, simplicial complexes, optimizers, and execution backends.
