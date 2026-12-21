import Arithion.QEquality

namespace Arithion
namespace QEquality

/--
A canonical rational certificate payload: a signed numerator and a positive,
coprime denominator. This is the mathematical shape emitted by the Python
kernel after its integer-pair normalization.
-/
structure CanonicalRational where
  numerator : Int
  denominator : Nat
  denominator_pos : 0 < denominator
  reduced : numerator.natAbs.Coprime denominator
  deriving DecidableEq, Repr

/-- Interpret a canonical certificate payload as Lean's exact rational. -/
def CanonicalRational.toRat (value : CanonicalRational) : Rat :=
  ⟨value.numerator, value.denominator, Nat.ne_of_gt value.denominator_pos, value.reduced⟩

@[simp] theorem CanonicalRational.toRat_num (value : CanonicalRational) :
    value.toRat.num = value.numerator := rfl

@[simp] theorem CanonicalRational.toRat_den (value : CanonicalRational) :
    value.toRat.den = value.denominator := rfl

/--
If the exact normalizer accepts a canonical numerator/denominator certificate,
the expression denotes precisely that rational pair in Lean's Rat semantics.
-/
theorem canonical_normalization_sound
    {expression : Expr} (certificate : CanonicalRational)
    (checked : normalizesTo expression certificate.toRat = true) :
    eval expression = certificate.toRat :=
  normalizesTo_sound checked

end QEquality
end Arithion
