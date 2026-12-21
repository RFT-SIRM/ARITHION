import Init.Data.Int.DivMod.Bootstrap
import Init.Data.Int.Lemmas
import Arithion.QEquality.CanonicalRational

namespace Arithion
namespace QEquality

def CanonicalRational.ofRat (value : Rat) : CanonicalRational where
  numerator := value.num
  denominator := value.den
  denominator_pos := value.den_pos
  reduced := value.reduced

@[simp] theorem CanonicalRational.toRat_ofRat (value : Rat) :
    (CanonicalRational.ofRat value).toRat = value := by
  apply Rat.ext <;> rfl

def pairFromNormalForm (numerator : Int) (denominator : Nat)
    (denominator_pos : 0 < denominator) : CanonicalRational :=
  CanonicalRational.ofRat
    (Rat.normalize numerator denominator (Nat.ne_of_gt denominator_pos))

@[simp] theorem pairFromNormalForm_toRat (numerator : Int) (denominator : Nat)
    (denominator_pos : 0 < denominator) :
    (pairFromNormalForm numerator denominator denominator_pos).toRat =
      Rat.normalize numerator denominator (Nat.ne_of_gt denominator_pos) := by
  exact CanonicalRational.toRat_ofRat _

/-- GCD-reduced addition on canonical rational pairs. -/
def addPair (left right : CanonicalRational) : CanonicalRational :=
  let common := Nat.gcd left.denominator right.denominator
  let leftFactor := left.denominator / common
  let rightFactor := right.denominator / common
  let numerator :=
    left.numerator * (rightFactor : Int) +
      right.numerator * (leftFactor : Int)
  let denominator := leftFactor * right.denominator
  pairFromNormalForm numerator denominator
    (Nat.mul_pos
      (Nat.div_gcd_pos_of_pos_left right.denominator left.denominator_pos)
      right.denominator_pos)

theorem addPair_toRat (left right : CanonicalRational) :
    (addPair left right).toRat = left.toRat + right.toRat := by
  let common := Nat.gcd left.denominator right.denominator
  let leftFactor := left.denominator / common
  let rightFactor := right.denominator / common
  let numerator :=
    left.numerator * (rightFactor : Int) +
      right.numerator * (leftFactor : Int)
  let denominator := leftFactor * right.denominator
  have hLeft : leftFactor * common = left.denominator := by
    exact Nat.div_mul_cancel (Nat.gcd_dvd_left left.denominator right.denominator)
  have hRight : rightFactor * common = right.denominator := by
    exact Nat.div_mul_cancel (Nat.gcd_dvd_right left.denominator right.denominator)
  have hLeftCast : (leftFactor : Int) * (common : Int) = (left.denominator : Int) := by
    have h := congrArg (fun value : Nat => (value : Int)) hLeft
    simpa only [Int.natCast_mul] using h
  have hRightCast : (rightFactor : Int) * (common : Int) = (right.denominator : Int) := by
    have h := congrArg (fun value : Nat => (value : Int)) hRight
    simpa only [Int.natCast_mul] using h
  have denominatorPos : 0 < leftFactor * right.denominator :=
    Nat.mul_pos
      (Nat.div_gcd_pos_of_pos_left right.denominator left.denominator_pos)
      right.denominator_pos
  have rawDenominatorPos : 0 < left.denominator * right.denominator :=
    Nat.mul_pos left.denominator_pos right.denominator_pos
  have hCross :
      (left.numerator * (rightFactor : Int) +
        right.numerator * (leftFactor : Int)) *
          ((left.denominator * right.denominator : Nat) : Int) =
        (left.numerator * (right.denominator : Int) +
          right.numerator * (left.denominator : Int)) *
          ((leftFactor * right.denominator : Nat) : Int) := by
    simp only [Int.natCast_mul]
    rw [← hLeftCast, ← hRightCast]
    simp only [Int.add_mul]
    ac_rfl
  have hNormalized :
      Rat.normalize numerator denominator (Nat.ne_of_gt denominatorPos) =
        Rat.normalize
          (left.numerator * (right.denominator : Int) +
            right.numerator * (left.denominator : Int))
          (left.denominator * right.denominator)
          (Nat.ne_of_gt rawDenominatorPos) := by
    exact
      (Rat.normalize_eq_iff
        (n₁ := numerator)
        (d₁ := denominator)
        (n₂ := left.numerator * (right.denominator : Int) +
          right.numerator * (left.denominator : Int))
        (d₂ := left.denominator * right.denominator)
        (Nat.ne_of_gt denominatorPos)
        (Nat.ne_of_gt rawDenominatorPos)).2 hCross
  calc
    (addPair left right).toRat =
        Rat.normalize numerator denominator (Nat.ne_of_gt denominatorPos) := by
          change (pairFromNormalForm numerator denominator denominatorPos).toRat =
            Rat.normalize numerator denominator (Nat.ne_of_gt denominatorPos)
          exact pairFromNormalForm_toRat numerator denominator denominatorPos
    _ =
        Rat.normalize
          (left.numerator * (right.denominator : Int) +
            right.numerator * (left.denominator : Int))
          (left.denominator * right.denominator)
          (Nat.ne_of_gt rawDenominatorPos) := hNormalized
    _ = left.toRat + right.toRat := by
      calc
        Rat.normalize
            (left.numerator * (right.denominator : Int) +
              right.numerator * (left.denominator : Int))
            (left.denominator * right.denominator)
            (Nat.ne_of_gt rawDenominatorPos)
          =
            Rat.normalize left.toRat.num left.toRat.den left.toRat.den_nz +
              Rat.normalize right.toRat.num right.toRat.den right.toRat.den_nz := by
                exact
                  (Rat.normalize_add_normalize
                    left.toRat.num right.toRat.num
                    left.toRat.den_nz right.toRat.den_nz).symm
        _ = left.toRat + right.toRat := by
          rw [Rat.normalize_self, Rat.normalize_self]

/-- Cross-cancelled multiplication on canonical rational pairs. -/
def multiplyPair (left right : CanonicalRational) : CanonicalRational :=
  let leftNumeratorGcd := Nat.gcd left.numerator.natAbs right.denominator
  let rightNumeratorGcd := Nat.gcd right.numerator.natAbs left.denominator
  let leftDenominator := left.denominator / rightNumeratorGcd
  let rightDenominator := right.denominator / leftNumeratorGcd
  pairFromNormalForm
    ((left.numerator / (leftNumeratorGcd : Int)) *
      (right.numerator / (rightNumeratorGcd : Int)))
    (leftDenominator * rightDenominator)
    (Nat.mul_pos
      (Nat.div_gcd_pos_of_pos_right right.numerator.natAbs left.denominator_pos)
      (Nat.div_gcd_pos_of_pos_right left.numerator.natAbs right.denominator_pos))

theorem multiplyPair_toRat (left right : CanonicalRational) :
    (multiplyPair left right).toRat = left.toRat * right.toRat := by
  let leftNumeratorGcd := Nat.gcd left.numerator.natAbs right.denominator
  let rightNumeratorGcd := Nat.gcd right.numerator.natAbs left.denominator
  let leftDenominator := left.denominator / rightNumeratorGcd
  let rightDenominator := right.denominator / leftNumeratorGcd
  have hLeftNumeratorDivides :
      (leftNumeratorGcd : Int) ∣ left.numerator :=
    Int.ofNat_dvd_left.mpr
      (Nat.gcd_dvd_left left.numerator.natAbs right.denominator)
  have hRightNumeratorDivides :
      (rightNumeratorGcd : Int) ∣ right.numerator :=
    Int.ofNat_dvd_left.mpr
      (Nat.gcd_dvd_left right.numerator.natAbs left.denominator)
  have hLeftDenominator :
      leftDenominator * rightNumeratorGcd = left.denominator :=
    Nat.div_mul_cancel
      (Nat.gcd_dvd_right right.numerator.natAbs left.denominator)
  have hRightDenominator :
      rightDenominator * leftNumeratorGcd = right.denominator :=
    Nat.div_mul_cancel
      (Nat.gcd_dvd_right left.numerator.natAbs right.denominator)
  have hLeftDenominatorCast :
      (leftDenominator : Int) * (rightNumeratorGcd : Int) =
        (left.denominator : Int) := by
    have h := congrArg (fun value : Nat => (value : Int)) hLeftDenominator
    simpa only [Int.natCast_mul] using h
  have hRightDenominatorCast :
      (rightDenominator : Int) * (leftNumeratorGcd : Int) =
        (right.denominator : Int) := by
    have h := congrArg (fun value : Nat => (value : Int)) hRightDenominator
    simpa only [Int.natCast_mul] using h
  have denominatorPos : 0 < leftDenominator * rightDenominator :=
    Nat.mul_pos
      (Nat.div_gcd_pos_of_pos_right right.numerator.natAbs left.denominator_pos)
      (Nat.div_gcd_pos_of_pos_right left.numerator.natAbs right.denominator_pos)
  have rawDenominatorPos : 0 < left.denominator * right.denominator :=
    Nat.mul_pos left.denominator_pos right.denominator_pos
  have hCross :
      ((left.numerator / (leftNumeratorGcd : Int)) *
        (right.numerator / (rightNumeratorGcd : Int))) *
          ((left.denominator * right.denominator : Nat) : Int) =
        (left.numerator * right.numerator) *
          ((leftDenominator * rightDenominator : Nat) : Int) := by
    simp only [Int.natCast_mul]
    rw [← hLeftDenominatorCast, ← hRightDenominatorCast]
    calc
      ((left.numerator / (leftNumeratorGcd : Int)) *
        (right.numerator / (rightNumeratorGcd : Int))) *
          (((leftDenominator : Int) * (rightNumeratorGcd : Int)) *
            ((rightDenominator : Int) * (leftNumeratorGcd : Int)))
        =
          (((left.numerator / (leftNumeratorGcd : Int)) *
              (leftNumeratorGcd : Int)) *
            ((right.numerator / (rightNumeratorGcd : Int)) *
              (rightNumeratorGcd : Int))) *
            ((leftDenominator : Int) * (rightDenominator : Int)) := by
              ac_rfl
      _ =
          (left.numerator * right.numerator) *
            ((leftDenominator : Int) * (rightDenominator : Int)) := by
              rw [Int.ediv_mul_cancel hLeftNumeratorDivides,
                Int.ediv_mul_cancel hRightNumeratorDivides]
  have hNormalized :
      Rat.normalize
          ((left.numerator / (leftNumeratorGcd : Int)) *
            (right.numerator / (rightNumeratorGcd : Int)))
          (leftDenominator * rightDenominator) (Nat.ne_of_gt denominatorPos) =
        Rat.normalize (left.numerator * right.numerator)
          (left.denominator * right.denominator)
          (Nat.ne_of_gt rawDenominatorPos) := by
    exact
      (Rat.normalize_eq_iff
        (n₁ := (left.numerator / (leftNumeratorGcd : Int)) *
          (right.numerator / (rightNumeratorGcd : Int)))
        (d₁ := leftDenominator * rightDenominator)
        (n₂ := left.numerator * right.numerator)
        (d₂ := left.denominator * right.denominator)
        (Nat.ne_of_gt denominatorPos)
        (Nat.ne_of_gt rawDenominatorPos)).2 hCross
  calc
    (multiplyPair left right).toRat =
        Rat.normalize
          ((left.numerator / (leftNumeratorGcd : Int)) *
            (right.numerator / (rightNumeratorGcd : Int)))
          (leftDenominator * rightDenominator) (Nat.ne_of_gt denominatorPos) := by
            change (pairFromNormalForm
              ((left.numerator / (leftNumeratorGcd : Int)) *
                (right.numerator / (rightNumeratorGcd : Int)))
              (leftDenominator * rightDenominator) denominatorPos).toRat =
                Rat.normalize
                  ((left.numerator / (leftNumeratorGcd : Int)) *
                    (right.numerator / (rightNumeratorGcd : Int)))
                  (leftDenominator * rightDenominator) (Nat.ne_of_gt denominatorPos)
            exact pairFromNormalForm_toRat _ _ _
    _ =
        Rat.normalize (left.numerator * right.numerator)
          (left.denominator * right.denominator)
          (Nat.ne_of_gt rawDenominatorPos) := hNormalized
    _ = left.toRat * right.toRat := by
      calc
        Rat.normalize (left.numerator * right.numerator)
            (left.denominator * right.denominator)
            (Nat.ne_of_gt rawDenominatorPos) =
          Rat.normalize left.toRat.num left.toRat.den left.toRat.den_nz *
            Rat.normalize right.toRat.num right.toRat.den right.toRat.den_nz := by
              exact
                (Rat.normalize_mul_normalize
                  left.toRat.num right.toRat.num
                  left.toRat.den_nz right.toRat.den_nz).symm
        _ = left.toRat * right.toRat := by
          rw [Rat.normalize_self, Rat.normalize_self]

/-- Negation leaves the positive denominator unchanged. -/
def negatePair (value : CanonicalRational) : CanonicalRational where
  numerator := -value.numerator
  denominator := value.denominator
  denominator_pos := value.denominator_pos
  reduced := by
    simpa only [Int.natAbs_neg] using value.reduced

/-- The pair negation algorithm denotes exact rational negation. -/
theorem negatePair_toRat (value : CanonicalRational) :
    (negatePair value).toRat = -value.toRat := by
  apply Rat.ext <;> rfl

/-- Recursive syntax whose constants are carried as canonical integer pairs. -/
inductive PairExpr where
  | const : CanonicalRational → PairExpr
  | add : PairExpr → PairExpr → PairExpr
  | mul : PairExpr → PairExpr → PairExpr
  | neg : PairExpr → PairExpr
  deriving DecidableEq, Repr

/-- Erase pair-specific representation while preserving expression structure. -/
def PairExpr.toExpr : PairExpr → Expr
  | .const value => .const value.toRat
  | .add left right => .add left.toExpr right.toExpr
  | .mul left right => .mul left.toExpr right.toExpr
  | .neg value => .neg value.toExpr

/-- Evaluate pair syntax by the corresponding canonical pair operations. -/
def evalPairExpr : PairExpr → CanonicalRational
  | .const value => value
  | .add left right => addPair (evalPairExpr left) (evalPairExpr right)
  | .mul left right => multiplyPair (evalPairExpr left) (evalPairExpr right)
  | .neg value => negatePair (evalPairExpr value)

/-- The recursive pair evaluator commutes with the Lean rational semantics. -/
theorem evalPairExpr_toExpr (expression : PairExpr) :
    (evalPairExpr expression).toRat = eval expression.toExpr := by
  induction expression with
  | const value =>
      rfl
  | add left right ihLeft ihRight =>
      change (addPair (evalPairExpr left) (evalPairExpr right)).toRat =
        eval left.toExpr + eval right.toExpr
      rw [addPair_toRat, ihLeft, ihRight]
  | mul left right ihLeft ihRight =>
      change (multiplyPair (evalPairExpr left) (evalPairExpr right)).toRat =
        eval left.toExpr * eval right.toExpr
      rw [multiplyPair_toRat, ihLeft, ihRight]
  | neg value ih =>
      change (negatePair (evalPairExpr value)).toRat = -eval value.toExpr
      rw [negatePair_toRat, ih]

end QEquality
end Arithion
