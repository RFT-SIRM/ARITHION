# Lean formalization of Q-equality proof kernel v0.1

**Scope:** a formal soundness model for the seven constructors specified in `proof-kernel-v0.1.md`. It does not change the Python proof-object format or enlarge the accepted expression language.

## Semantic model

`formalization/Arithion/QEquality.lean` defines closed expressions with exactly four forms: rational constant, addition, multiplication, and negation. Their denotation is computed in Lean's `Rat` type, whose rational values use a canonical numerator/denominator representation.

A derivation is indexed by its exact syntactic endpoints. Its constructors are reflexivity, symmetry, transitivity, additive congruence, multiplicative congruence, negation congruence, and normalization. The transitivity rule therefore requires the middle expression to be the same indexed expression, not merely extensionally equal.

The normalization constructor carries one proposed rational normal form and two Boolean computation checks. Each check is `decide (eval expression = normalForm)`; the lemma `normalizesTo_sound` converts a successful check into the corresponding equality. The main theorem `sound` proves by induction that every derivation has equal endpoint denotations.

## Deliberate boundary

This is a formalization of the mathematical judgment and its proof-rule soundness argument. It is not a Lean implementation of the JSON parser, Python checker, Python integer arithmetic, or proof-object wire format. In particular, it does not yet prove that the Python implementation's normalization routine refines `normalizesTo`. That cross-implementation refinement is a separate future obligation.

No commutativity, associativity, distributivity, cancellation, variables, hypotheses, quantifiers, or extra proof constructors are introduced. No Mathlib dependency is required; the model uses Lean's core rational type.

## Canonical rational-pair bridge

`Arithion.QEquality.CanonicalRational` models a proof certificate's mathematical payload as a signed integer numerator and a positive natural denominator, with a coprimality invariant. Its `toRat` interpretation constructs Lean's core `Rat` directly from those fields. Projection lemmas preserve the exact numerator and denominator. The theorem `canonical_normalization_sound` shows that a successful Lean normal-form check for this payload gives the claimed exact rational denotation.

This is a representation-level bridge only. It does not prove that the Python parser accepts exactly this structure, that Python's integer-pair arithmetic refines Lean's operations, or that a JSON proof object maps to this Lean certificate.
