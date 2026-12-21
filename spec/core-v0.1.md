# Arithion Core Semantics v0.1

**Status:** Bootstrap specification. Implemented subset only.

## 1. Semantic principles

1. A term has one explicit type.
2. Type checking precedes evaluation.
3. Scalar domains are distinct. There is no implicit coercion between \`Q\` and \`Q(i)\`.
4. Matrix dimensions are part of the type.
5. Multiplication is not assumed commutative.
6. Exact arithmetic and approximate arithmetic are distinct semantic domains.
7. Evaluation of a closed finite term is not, by itself, a proof of a universally quantified statement.

## 2. Initial types

| Type | Meaning | Implemented |
|---|---|---:|
| \`Bool\` | Boolean truth values | Yes |
| \`Rat\` | Exact rational field \`Q\` | Yes |
| \`GaussianRat\` | Exact field \`Q(i)\` | Yes |
| \`Matrix(m,n,T)\` | \`m\` by \`n\` matrix over scalar type \`T\` | Yes, for \`Rat\` or \`GaussianRat\` |
| \`Nat\`, \`Int\` | Natural and integer domains | No |
| \`Real\`, \`Complex\` | Exact or approximate real/complex models | No; meanings must be selected explicitly |
| \`Vector(n,T)\`, \`Product\`, \`Sum\`, \`Function\` | Structured types | No |
| Algebraic interfaces | Group, ring, field, module, algebra, etc. | Design target, not yet implemented |

## 3. Initial terms

The implemented core expression nodes are:

- \`Const(value, type)\`
- \`Add(left, right)\`
- \`Mul(left, right)\`
- \`Equal(left, right)\`
- \`Trace(matrix)\`
- \`Conjugate(value)\`

The type checker rejects operands with unequal types. Addition is defined for equal scalar types and equal matrix types. Multiplication is defined for equal scalar types and compatible matrix dimensions. Trace requires a square matrix. Conjugation is defined for \`GaussianRat\` and matrices over \`GaussianRat\`.

For matrices, \`Matrix(m,k,T) * Matrix(k,n,T)\` has type \`Matrix(m,n,T)\`. For scalars, multiplication preserves the scalar type. No commutativity rule is implied.

## 4. Exact domains

\`Rat\` is represented by reduced rational values. \`GaussianRat\` is represented by pairs \`(a,b)\` of rationals denoting \`a + bi\`, with \`i^2 = -1\`. Addition and multiplication follow the field operations exactly.

For \`z = a + bi\`, conjugation is \`a - bi\`, and the squared norm is \`a^2 + b^2\`.

## 5. Matrix semantics

A finite matrix is a non-empty rectangular array over one scalar domain. Matrix multiplication uses the usual ordered sum \`C[i,j] = Σ_k A[i,k] * B[k,j]\`. The order of factors is preserved. Trace is the sum of diagonal entries and is only defined for square matrices.

A block matrix with equal-sized blocks can be flattened by concatenating block rows and local rows. The implementation tests the concrete identities

- \`flatten(A *block B) = flatten(A) * flatten(B)\`;
- \`blockTrace(A) = trace(flatten(A))\`.

The tests establish these identities only for the finite instances executed. A universal theorem requires a separate proof.

## 6. Error behavior

Ill-typed terms raise \`TypeCheckError\` before evaluation. Invalid matrix shapes and division by zero raise explicit exceptions. No fallback to floating-point arithmetic is permitted.

## 7. Planned extensions (not part of v0.1)

- modules, function definitions, lexical scopes, and a parser;
- algebraic structures with explicit law witnesses;
- dependent dimensions and finite index types;
- proof objects and a minimal certificate checker;
- interval arithmetic and floating-point domains with explicit rounding/error semantics;
- recursive finite structures, graph and simplicial-complex libraries;
- optimizer and execution backends.
