import Init.Data.Rat.Lemmas

namespace Arithion
namespace QEquality

/-- Closed syntax for the rational-expression fragment of proof-kernel v0.1. -/
inductive Expr where
  | const : Rat → Expr
  | add : Expr → Expr → Expr
  | mul : Expr → Expr → Expr
  | neg : Expr → Expr
  deriving DecidableEq, Repr

/-- Exact denotational semantics in Lean's canonical rational numbers. -/
def eval : Expr → Rat
  | .const q => q
  | .add left right => eval left + eval right
  | .mul left right => eval left * eval right
  | .neg value => -eval value

/-- The normal-form test used by the normalization proof rule. -/
def normalizesTo (expression : Expr) (normalForm : Rat) : Bool :=
  decide (eval expression = normalForm)

/-- A successful exact normal-form test implies equality in the rational semantics. -/
theorem normalizesTo_sound {expression : Expr} {normalForm : Rat}
    (checked : normalizesTo expression normalForm = true) :
    eval expression = normalForm := by
  unfold normalizesTo at checked
  exact of_decide_eq_true checked

/--
Derivations for the seven proof constructors in the Python Q-equality v0.1
kernel. The indices are the syntactic proposition being derived; the only
semantic computation rule is exact rational normalization.
-/
inductive Derivation : Expr → Expr → Prop where
  | refl (expression : Expr) :
      Derivation expression expression
  | symm {left right : Expr} :
      Derivation left right → Derivation right left
  | trans {left middle right : Expr} :
      Derivation left middle → Derivation middle right → Derivation left right
  | congrAdd {left₁ right₁ left₂ right₂ : Expr} :
      Derivation left₁ right₁ →
      Derivation left₂ right₂ →
      Derivation (.add left₁ left₂) (.add right₁ right₂)
  | congrMul {left₁ right₁ left₂ right₂ : Expr} :
      Derivation left₁ right₁ →
      Derivation left₂ right₂ →
      Derivation (.mul left₁ left₂) (.mul right₁ right₂)
  | congrNeg {left right : Expr} :
      Derivation left right → Derivation (.neg left) (.neg right)
  | normalize {left right : Expr} (normalForm : Rat)
      (leftChecked : normalizesTo left normalForm = true)
      (rightChecked : normalizesTo right normalForm = true) :
      Derivation left right

/--
Soundness of every accepted derivation: the two endpoint expressions have
exactly equal values in Rat. No commutativity, associativity, distributivity,
or other algebraic rewrite is assumed by the proof rules.
-/
theorem sound {left right : Expr} (proof : Derivation left right) :
    eval left = eval right := by
  induction proof with
  | refl _ => rfl
  | symm _ inductionHypothesis =>
      exact inductionHypothesis.symm
  | trans _ _ firstHypothesis secondHypothesis =>
      exact firstHypothesis.trans secondHypothesis
  | congrAdd _ _ leftHypothesis rightHypothesis =>
      simp [eval, leftHypothesis, rightHypothesis]
  | congrMul _ _ leftHypothesis rightHypothesis =>
      simp [eval, leftHypothesis, rightHypothesis]
  | congrNeg _ inductionHypothesis =>
      simp [eval, inductionHypothesis]
  | normalize _ leftChecked rightChecked =>
      exact (normalizesTo_sound leftChecked).trans
        (normalizesTo_sound rightChecked).symm

end QEquality
end Arithion
