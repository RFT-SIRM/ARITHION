# Algebraic Structures v0.1

**Status:** Executable signatures and law records are implemented. Universal law proofs are not.

## 1. Structure hierarchy

Arithion composes structures from operations and explicit law profiles. A structure name is not inferred from available operations alone.

| Structure | Operations | Additional laws |
|---|---|---|
| Semigroup | Binary operation | Associativity |
| Monoid | Semigroup and identity | Left and right identity |
| Group | Monoid and inverse | Left and right inverse |
| Abelian group | Group | Commutativity |
| Semiring | Additive commutative monoid and multiplicative monoid | Left/right distributivity and zero absorption |
| Ring | Additive abelian group and multiplicative monoid | Semiring laws plus additive inverses |
| Field | Nontrivial commutative ring and nonzero inverse | Multiplicative commutativity, inverse for nonzero values, zero distinct from one |

Multiplication in a semiring or ring is not required to be commutative. This is necessary for matrix algebras and operator algebras. A field adds multiplicative commutativity. A semiring has no additive inverse operation; it supports Boolean and counting-style computations that do not support subtraction.

## 2. Law profiles and evidence

Each structure carries a LawProfile. A law record has a stable identifier, an evidence status, and a textual basis.

- ASSUMED — part of the declared model; not checked by an Arithion proof kernel.
- FINITE_TESTED — specified finite cases were checked; this is not a universal proof.
- OPEN — not established for this model.

The current runtime cannot issue FORMALLY_PROVED records. That status must wait for a separate proof-certificate format and trusted checker. Finite test results do not upgrade a structure's law profile. Finite checker results carry FINITE_TESTED explicitly.

## 3. Built-in exact fields

The first scalar fields are Q, represented by exact rational fractions, and Q(i), represented by pairs of exact rational values. They are assembled from additive and multiplicative structures. Their standard field laws are marked ASSUMED. check_field_laws tests finite samples and reports case counts; it does not prove the field axioms.

The executable field interface is generic over user-supplied carrier types. GF(5) is a test model showing that the interface is not limited to built-in scalar representations. Only Q and Q(i) are currently registered in the expression core.

## 4. Noncommutative and no-subtraction examples

The Boolean semiring uses disjunction as addition and conjunction as multiplication. It has no subtraction operation.

The permutation group S3 is noncommutative. The matrix ring M2(Q) is also noncommutative under multiplication. The regression suite checks finite instances and confirms order dependence, but does not claim universal theorem proofs.

## 5. Typed adjoint

The core expression language includes Adjoint(A). If A has type Matrix(m,n,T), its adjoint has type Matrix(n,m,T). Evaluation conjugates scalar entries and transposes the matrix. This is distinct from entrywise Conjugate(A). The current tests check (AB)† = B†A† on a concrete Q(i) instance; no general theorem is claimed.

## 6. Implementation boundary

The current implementation provides executable signatures, operation dispatch, law-profile completeness checks, and finite regression checkers. It does not yet provide proof witnesses, a dependent type system, modules over a ring, or a trusted certificate checker. The current status must not be described as formal verification of algebraic axioms.
