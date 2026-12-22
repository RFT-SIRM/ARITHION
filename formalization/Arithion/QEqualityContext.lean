import Init.Data.Rat.Lemmas

namespace Arithion
namespace QEqualityContext

/-- Rational expressions with variables indexed by a finite symbol table. -/
inductive Expr (variableCount : Nat) where
  | const : Rat → Expr variableCount
  | variable : Fin variableCount → Expr variableCount
  | add : Expr variableCount → Expr variableCount → Expr variableCount
  | mul : Expr variableCount → Expr variableCount → Expr variableCount
  | neg : Expr variableCount → Expr variableCount
  deriving DecidableEq, Repr

/-- Denotation under one assignment of rational values to the variable table. -/
def eval {variableCount : Nat} (environment : Fin variableCount → Rat) :
    Expr variableCount → Rat
  | .const value => value
  | .variable index => environment index
  | .add left right => eval environment left + eval environment right
  | .mul left right => eval environment left * eval environment right
  | .neg value => -eval environment value

/-- True exactly for expressions containing no variable node. -/
def isClosed {variableCount : Nat} : Expr variableCount → Bool
  | .const _ => true
  | .variable _ => false
  | .add left right => isClosed left && isClosed right
  | .mul left right => isClosed left && isClosed right
  | .neg value => isClosed value

/-- Evaluate closed expressions in a fixed environment for the normalizer. -/
def defaultEnvironment {variableCount : Nat} : Fin variableCount → Rat :=
  fun _ => 0

/-- Exact normal-form test; its sound use is restricted to closed expressions. -/
def normalizesTo {variableCount : Nat} (expression : Expr variableCount)
    (normalForm : Rat) : Bool :=
  decide (eval defaultEnvironment expression = normalForm)

/-- A successful exact normal-form test proves the stated denotation. -/
theorem normalizesTo_sound {variableCount : Nat}
    {expression : Expr variableCount} {normalForm : Rat}
    (checked : normalizesTo expression normalForm = true) :
    eval defaultEnvironment expression = normalForm := by
  unfold normalizesTo at checked
  exact of_decide_eq_true checked

/-- A closed expression has the same denotation in every environment. -/
theorem eval_eq_default_of_closed {variableCount : Nat}
    (environment : Fin variableCount → Rat) :
    ∀ expression : Expr variableCount,
      isClosed expression = true →
      eval environment expression = eval defaultEnvironment expression := by
  intro expression
  induction expression with
  | const value =>
      intro _
      rfl
  | variable index =>
      intro h
      simp [isClosed] at h
  | add left right ihLeft ihRight =>
      intro h
      have hParts : isClosed left = true ∧ isClosed right = true := by
        simpa [isClosed] using h
      simp [eval, ihLeft hParts.1, ihRight hParts.2]
  | mul left right ihLeft ihRight =>
      intro h
      have hParts : isClosed left = true ∧ isClosed right = true := by
        simpa [isClosed] using h
      simp [eval, ihLeft hParts.1, ihRight hParts.2]
  | neg value ih =>
      intro h
      have hValue : isClosed value = true := by
        simpa [isClosed] using h
      simp [eval, ih hValue]

/-- The context is satisfied when every listed equality holds in the environment. -/
def ContextSatisfies {variableCount : Nat}
    (assumptions : List (Expr variableCount × Expr variableCount))
    (environment : Fin variableCount → Rat) : Prop :=
  ∀ {left right}, (left, right) ∈ assumptions →
    eval environment left = eval environment right

/--
Derivations of conditional rational equalities. The assumption rule refers to
an exact member of the supplied ordered context; normalization is closed-only.
-/
inductive Derivation {variableCount : Nat}
    (assumptions : List (Expr variableCount × Expr variableCount)) :
    Expr variableCount → Expr variableCount → Prop where
  | refl (expression : Expr variableCount) :
      Derivation assumptions expression expression
  | assumption {left right : Expr variableCount}
      (member : (left, right) ∈ assumptions) :
      Derivation assumptions left right
  | symm {left right : Expr variableCount} :
      Derivation assumptions left right → Derivation assumptions right left
  | trans {left middle right : Expr variableCount} :
      Derivation assumptions left middle →
      Derivation assumptions middle right →
      Derivation assumptions left right
  | congrAdd {left₁ right₁ left₂ right₂ : Expr variableCount} :
      Derivation assumptions left₁ right₁ →
      Derivation assumptions left₂ right₂ →
      Derivation assumptions (.add left₁ left₂) (.add right₁ right₂)
  | congrMul {left₁ right₁ left₂ right₂ : Expr variableCount} :
      Derivation assumptions left₁ right₁ →
      Derivation assumptions left₂ right₂ →
      Derivation assumptions (.mul left₁ left₂) (.mul right₁ right₂)
  | congrNeg {left right : Expr variableCount} :
      Derivation assumptions left right →
      Derivation assumptions (.neg left) (.neg right)
  | normalize {left right : Expr variableCount} (normalForm : Rat)
      (leftClosed : isClosed left = true)
      (rightClosed : isClosed right = true)
      (leftChecked : normalizesTo left normalForm = true)
      (rightChecked : normalizesTo right normalForm = true) :
      Derivation assumptions left right

/--
Soundness is relative to the context: every rational assignment satisfying
all assumptions also satisfies the conclusion. No consistency of the context
is asserted or required.
-/
theorem sound {variableCount : Nat}
    {assumptions : List (Expr variableCount × Expr variableCount)}
    {left right : Expr variableCount}
    (proof : Derivation assumptions left right) :
    ∀ environment, ContextSatisfies assumptions environment →
      eval environment left = eval environment right := by
  induction proof with
  | refl _ =>
      intro environment _
      rfl
  | assumption member =>
      intro environment satisfies
      exact satisfies member
  | symm _ inductionHypothesis =>
      intro environment satisfies
      exact (inductionHypothesis environment satisfies).symm
  | trans _ _ firstHypothesis secondHypothesis =>
      intro environment satisfies
      exact (firstHypothesis environment satisfies).trans
        (secondHypothesis environment satisfies)
  | congrAdd _ _ leftHypothesis rightHypothesis =>
      intro environment satisfies
      simp [eval, leftHypothesis environment satisfies,
        rightHypothesis environment satisfies]
  | congrMul _ _ leftHypothesis rightHypothesis =>
      intro environment satisfies
      simp [eval, leftHypothesis environment satisfies,
        rightHypothesis environment satisfies]
  | congrNeg _ inductionHypothesis =>
      intro environment satisfies
      simp [eval, inductionHypothesis environment satisfies]
  | normalize normalForm leftClosed rightClosed leftChecked rightChecked =>
      intro environment _
      have leftDefault : eval defaultEnvironment left = normalForm :=
        normalizesTo_sound leftChecked
      have rightDefault : eval defaultEnvironment right = normalForm :=
        normalizesTo_sound rightChecked
      have leftValue : eval environment left = normalForm :=
        (eval_eq_default_of_closed environment left leftClosed).trans leftDefault
      have rightValue : eval environment right = normalForm :=
        (eval_eq_default_of_closed environment right rightClosed).trans rightDefault
      exact leftValue.trans rightValue.symm

end QEqualityContext
end Arithion
