# Exact scalar arithmetic extension — Core v0.2

**Status:** Implemented in the development branch; not yet part of a published release.

## Scope

This extension adds two typed core-term constructors over the existing exact
scalar fields:

- `Div(left, right)`: exact scalar division.
- `PowInt(base, exponent)`: exact integer exponentiation.

The extension applies only to `Rat` (Q) and `GaussianRat` (Q(i)). It does not
introduce implicit coercions between the fields, matrix division, general
rational exponents, or approximate arithmetic.

## Typing rules

For either exact scalar field T in {Q, Q(i)}:

- If `left : T` and `right : T`, then `Div(left, right) : T`.
- If `base : T` and exponent n is a valid bounded integer literal, then
  `PowInt(base, n) : T`.

Division and integer power reject matrices, vectors, tensors, booleans, and
operands from different scalar fields during type inference, before evaluation.

## Exact evaluation

Division delegates to the exact scalar carriers:

- Q uses Python's exact `fractions.Fraction` division.
- Q(i) uses `GaussianRational` division, multiplying by the conjugate and
  dividing by the exact rational norm.

A zero denominator raises `ZeroDivisionError`. No floating-point conversion
or fallback is permitted.

Integer powers use exponentiation by squaring over exact scalar multiplication.
The exponent must be a built-in `int`; booleans and floating-point values are
rejected. The maximum absolute exponent is 64.

- For n > 0, the value is the exact n-fold product.
- For n = 0 and a nonzero base, the result is the exact multiplicative identity.
- `0^0` is undefined in this core and raises `EvaluationError`.
- For n < 0 and a nonzero base, the result is the reciprocal of the positive
  integer power.
- Zero raised to a negative exponent raises `ZeroDivisionError`.

## Canonical term serialization

Terms containing `Div` or `PowInt` use the `arithion-core` term serialization
version 4.

The wire forms are:

```json
{
  "tag": "div",
  "left": {"tag": "const", "type": {"tag": "rat"}, "value": {"tag": "q", "numerator": "1", "denominator": "2"}},
  "right": {"tag": "const", "type": {"tag": "rat"}, "value": {"tag": "q", "numerator": "3", "denominator": "4"}}
}
```

```json
{
  "tag": "pow-int",
  "base": {"tag": "const", "type": {"tag": "rat"}, "value": {"tag": "q", "numerator": "2", "denominator": "3"}},
  "exponent": "-3"
}
```

The exponent is a canonical decimal integer string. Version 1, 2, and 3 term
documents remain supported and retain their existing encodings. A v1–v3
document containing a v4-only node is rejected.

## Verification boundary

The implementation is type-checked and executed by the Python core. Regression
tests cover Q and Q(i), negative and zero powers, division by zero, scalar-field
mismatches, rejection of non-scalar operands, exponent bounds, float/bool
rejection, and v4 serialization round-trips.

This change does not add division or power syntax to the source-language
parser/compiler. It does not extend the rational-equality proof kernel or its
Lean formalization. Passing exact execution tests is finite regression evidence,
not a Lean proof of the Python evaluator.
