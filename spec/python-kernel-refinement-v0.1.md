# Python Q-kernel refinement correspondence v0.1

**Status:** test-backed correspondence specification. This document records the exact semantic mapping and the proof obligations for connecting the Python implementation to the Lean model. It is not itself a formal proof that the Python program refines Lean.

## 1. Scope

This review is limited to the closed rational expression fragment in `spec/proof-kernel-v0.1.md` and the implementation in `src/arithion/core/proof_kernel.py` at revision `676385b6edbbfb957583f2ef3361a0138143c9e2`.

The four Python expression constructors map structurally to `Arithion.QEquality.Expr`:

| Python constructor | Lean constructor | Payload mapping |
|---|---|---|
| `QConst(Rational(n, d))` | `Expr.const` | `CanonicalRational(n, d).toRat` |
| `QAdd(a, b)` | `Expr.add` | recursively map `a`, then `b` |
| `QMul(a, b)` | `Expr.mul` | recursively map `a`, then `b` |
| `QNeg(a)` | `Expr.neg` | recursively map `a` |

The mapping preserves node kind and operand order. It does not identify expressions merely because they have equal rational values. In particular, commutativity and associativity are not syntax-level rewrites.

## 2. Canonical rational-pair invariant

A Python `Rational(n, d)` accepted by the primary kernel satisfies:

- `n` and `d` are exact Python integers (`bool` is rejected);
- `0 < d`;
- `gcd(abs(n), d) = 1`;
- `abs(n) < 10^4096` and `d < 10^4096`.

The mathematical part of this invariant corresponds to `CanonicalRational` in `formalization/Arithion/QEquality/CanonicalRational.lean`: a signed numerator, positive denominator, and coprimality proof. The 4096-digit limit is an implementation resource policy and is not encoded in Lean's mathematical `Rat` type.

## 3. Integer-pair operations

All operations return canonical pairs.

### Normalization: `_make_rational(n, d)`

Reject non-integer components and `d = 0`. If `d < 0`, negate both components. Let `g = gcd(abs(n), d)`; return `(n / g, d / g)`. Construction of `Rational` rechecks the range, positivity, and coprimality invariants.

### Addition: `_add((n₁,d₁), (n₂,d₂))`

Let `g = gcd(d₁,d₂)`, `u = d₁/g`, and `v = d₂/g`. Form

`n = n₁·v + n₂·u`, `d = u·d₂`,

then pass `(n,d)` through `_make_rational`. This is the gcd-reduced common-denominator algorithm used by the Python implementation.

### Multiplication: `_multiply((n₁,d₁), (n₂,d₂))`

Let `g₁ = gcd(abs(n₁),d₂)` and `g₂ = gcd(abs(n₂),d₁)`. Form

`n = (n₁/g₁)·(n₂/g₂)`, `d = (d₁/g₂)·(d₂/g₁)`,

then construct `Rational(n,d)` directly. The cross-cancellation algorithm relies on the canonical input-pair invariants to leave the output reduced; the constructor checks that invariant at runtime. This avoids avoidable intermediate integer growth.

### Negation: `_negate((n,d))`

Return `(-n,d)`. Positivity and coprimality are preserved.

## 4. Expression evaluation correspondence

`_evaluate_expression` maps the four Python node types recursively and evaluates them with `_add`, `_multiply`, and `_negate`. The intended semantic commuting relation is:

`Fraction(evalPython(e)) = evalLean(mapExpr(e))`.

Here `Fraction` is an independent executable arithmetic oracle used in tests. It provides strong regression evidence but is not a proof assistant and is not part of the checker implementation.

## 5. Executed correspondence cases

`tests/test_proof_kernel_refinement.py` checks:

- canonical normalization, including negative denominators and zero numerators;
- addition with shared and coprime denominators, mixed signs, cancellation to zero, and final reduction;
- multiplication with both cross-cancellation factors active, zero, positive and negative operands, and reciprocal cancellation;
- negation and preservation of the denominator;
- a deterministic 1000-pair arithmetic corpus (`seed=20261223`);
- all four expression constructors, operand-order preservation, and a deterministic 500-expression recursive corpus (`seed=20261224`);
- valid 4096-digit inputs whose product cross-cancels to one, plus addition reducing to one.

These are finite test results only. They do not prove all possible Python inputs or resource behavior.

## 6. Required formal obligations before claiming refinement

The next Lean work must prove, for canonical inputs:

1. The pair-to-`Rat` interpretation preserves numerator and denominator exactly.
2. The mathematical result of the Python addition algorithm denotes `a.toRat + b.toRat`.
3. The cross-cancelled multiplication result denotes `a.toRat * b.toRat`.
4. Negating a pair denotes `-a.toRat`.
5. Recursive mapping of each Python expression constructor commutes with `eval`.

A theorem about the mathematical formulas is not by itself a proof that the Python source implements those formulas. A complete implementation-refinement argument must additionally connect the actual Python operations, integer division, gcd behavior, constructor validation, parser, and configured resource bounds to the formal model.

## 7. Explicit non-claims

This stage does not verify the Python interpreter, Python's integer or `gcd` implementation, proof-object JSON parsing, SHA-256 handling, or the entire Python proof checker. It does not change the seven proof rules or certify Q(i), matrices, tensors, or physical results. The Python checker remains in the trusted computing base.
