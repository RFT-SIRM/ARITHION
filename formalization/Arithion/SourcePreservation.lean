import Arithion.QEquality

namespace Arithion
namespace SourcePreservation

inductive SourceType where
  | rat
  | gaussianRat
  | bool
  | function : SourceType → SourceType → SourceType
  deriving DecidableEq, Repr

inductive CoreType where
  | rat
  | gaussianRat
  | bool
  | function : CoreType → CoreType → CoreType
  deriving DecidableEq, Repr

def lowerType : SourceType → CoreType
  | .rat => .rat
  | .gaussianRat => .gaussianRat
  | .bool => .bool
  | .function domain codomain =>
      .function (lowerType domain) (lowerType codomain)

abbrev Name := Nat
abbrev SourceContext := Name → Option SourceType
abbrev CoreContext := Name → Option CoreType

def extendSource (context : SourceContext) (name : Name) (type : SourceType) :
    SourceContext :=
  fun candidate => if candidate = name then some type else context candidate

def extendCore (context : CoreContext) (name : Name) (type : CoreType) :
    CoreContext :=
  fun candidate => if candidate = name then some type else context candidate

/--
Name resolution is an explicit precondition: a resolved source name is
already represented by the same internal identifier in the core context,
with its structurally translated type.
-/
def ContextAgreement (source : SourceContext) (core : CoreContext) : Prop :=
  ∀ name type, source name = some type →
    core name = some (lowerType type)

theorem contextAgreement_extend
    {source : SourceContext} {core : CoreContext}
    (agreement : ContextAgreement source core)
    (name : Name) (type : SourceType) :
    ContextAgreement
      (extendSource source name type)
      (extendCore core name (lowerType type)) := by
  intro candidate candidateType resolved
  by_cases same : candidate = name
  · subst candidate
    have typeEq : type = candidateType := by
      simpa [extendSource] using resolved
    subst candidateType
    simp [extendCore]
  · have oldResolved : source candidate = some candidateType := by
      simpa [extendSource, same] using resolved
    have oldTarget := agreement candidate candidateType oldResolved
    simpa [extendCore, same] using oldTarget

/--
Resolved source expressions. Free variable identifiers already use the
internal numeric names selected by the resolver. Parsing and resolution are
outside this formal model.
-/
inductive SourceExpr where
  | rational : Rat → SourceExpr
  | boolean : Bool → SourceExpr
  | variable : Name → SourceExpr
  | add : SourceExpr → SourceExpr → SourceExpr
  | multiply : SourceExpr → SourceExpr → SourceExpr
  | equal : SourceExpr → SourceExpr → SourceExpr
  | lambda : Name → SourceType → SourceExpr → SourceExpr
  | apply : SourceExpr → SourceExpr → SourceExpr
  | letIn : Name → SourceType → SourceExpr → SourceExpr → SourceExpr
  deriving DecidableEq

/-- Core terms emitted for this source-expression fragment. -/
inductive CoreTerm where
  | rational : Rat → CoreTerm
  | boolean : Bool → CoreTerm
  | variable : Name → CoreTerm
  | add : CoreTerm → CoreTerm → CoreTerm
  | multiply : CoreTerm → CoreTerm → CoreTerm
  | equal : CoreTerm → CoreTerm → CoreTerm
  | lambda : Name → CoreType → CoreTerm → CoreTerm
  | apply : CoreTerm → CoreTerm → CoreTerm
  | letIn : Name → CoreTerm → CoreTerm → CoreTerm

/--
Structural lowering for resolved expressions. A source local-let annotation
is checked by source typing and erased in the target term, whose let rule
infers the bound type.
-/
def lower : SourceExpr → CoreTerm
  | .rational value => .rational value
  | .boolean value => .boolean value
  | .variable name => .variable name
  | .add left right => .add (lower left) (lower right)
  | .multiply left right => .multiply (lower left) (lower right)
  | .equal left right => .equal (lower left) (lower right)
  | .lambda name domain body =>
      .lambda name (lowerType domain) (lower body)
  | .apply function argument =>
      .apply (lower function) (lower argument)
  | .letIn name _ value body =>
      .letIn name (lower value) (lower body)

/-- Typing rules for resolved source expressions. -/
inductive SourceHasType : SourceContext → SourceExpr → SourceType → Prop where
  | rational (context : SourceContext) (value : Rat) :
      SourceHasType context (.rational value) .rat
  | boolean (context : SourceContext) (value : Bool) :
      SourceHasType context (.boolean value) .bool
  | lookup (context : SourceContext) (name : Name) (type : SourceType)
      (resolved : context name = some type) :
      SourceHasType context (.variable name) type
  | addRat {context : SourceContext} {left right : SourceExpr}
      (leftTyped : SourceHasType context left .rat)
      (rightTyped : SourceHasType context right .rat) :
      SourceHasType context (.add left right) .rat
  | addGaussianRat {context : SourceContext} {left right : SourceExpr}
      (leftTyped : SourceHasType context left .gaussianRat)
      (rightTyped : SourceHasType context right .gaussianRat) :
      SourceHasType context (.add left right) .gaussianRat
  | multiplyRat {context : SourceContext} {left right : SourceExpr}
      (leftTyped : SourceHasType context left .rat)
      (rightTyped : SourceHasType context right .rat) :
      SourceHasType context (.multiply left right) .rat
  | multiplyGaussianRat {context : SourceContext} {left right : SourceExpr}
      (leftTyped : SourceHasType context left .gaussianRat)
      (rightTyped : SourceHasType context right .gaussianRat) :
      SourceHasType context (.multiply left right) .gaussianRat
  | equalRat {context : SourceContext} {left right : SourceExpr}
      (leftTyped : SourceHasType context left .rat)
      (rightTyped : SourceHasType context right .rat) :
      SourceHasType context (.equal left right) .bool
  | equalGaussianRat {context : SourceContext} {left right : SourceExpr}
      (leftTyped : SourceHasType context left .gaussianRat)
      (rightTyped : SourceHasType context right .gaussianRat) :
      SourceHasType context (.equal left right) .bool
  | equalBool {context : SourceContext} {left right : SourceExpr}
      (leftTyped : SourceHasType context left .bool)
      (rightTyped : SourceHasType context right .bool) :
      SourceHasType context (.equal left right) .bool
  | lambda (context : SourceContext) (parameter : Name) (domain : SourceType)
      {body : SourceExpr} {codomain : SourceType}
      (bodyTyped :
        SourceHasType (extendSource context parameter domain) body codomain) :
      SourceHasType context (.lambda parameter domain body)
        (.function domain codomain)
  | apply {context : SourceContext} {function argument : SourceExpr}
      {domain codomain : SourceType}
      (functionTyped :
        SourceHasType context function (.function domain codomain))
      (argumentTyped : SourceHasType context argument domain) :
      SourceHasType context (.apply function argument) codomain
  | letIn (context : SourceContext) (name : Name) (annotation : SourceType)
      {value body : SourceExpr} {result : SourceType}
      (valueTyped : SourceHasType context value annotation)
      (bodyTyped :
        SourceHasType (extendSource context name annotation) body result) :
      SourceHasType context (.letIn name annotation value body) result



/--
A source type together with a derivation for the exact resolved expression
and context. This keeps the proof in Prop while returning evidence in Type.
-/
structure InferredSourceTyping (context : SourceContext) (expression : SourceExpr) where
  inferredType : SourceType
  derivation : SourceHasType context expression inferredType

/--
Syntax-directed type inference for the resolved source language. Every
successful result contains a derivation in SourceHasType; ill-typed or
unresolved expressions return none.
-/
def inferSourceTypeWithEvidence (context : SourceContext) :
    (expression : SourceExpr) → Option (InferredSourceTyping context expression)
  | .rational value =>
      some ⟨.rat, SourceHasType.rational context value⟩
  | .boolean value =>
      some ⟨.bool, SourceHasType.boolean context value⟩
  | .variable name =>
      match resolved : context name with
      | none => none
      | some type =>
          some ⟨type, SourceHasType.lookup context name type resolved⟩
  | .add left right =>
      match inferSourceTypeWithEvidence context left,
          inferSourceTypeWithEvidence context right with
      | some ⟨.rat, leftTyped⟩, some ⟨.rat, rightTyped⟩ =>
          some ⟨.rat, SourceHasType.addRat leftTyped rightTyped⟩
      | some ⟨.gaussianRat, leftTyped⟩, some ⟨.gaussianRat, rightTyped⟩ =>
          some ⟨.gaussianRat, SourceHasType.addGaussianRat leftTyped rightTyped⟩
      | _, _ => none
  | .multiply left right =>
      match inferSourceTypeWithEvidence context left,
          inferSourceTypeWithEvidence context right with
      | some ⟨.rat, leftTyped⟩, some ⟨.rat, rightTyped⟩ =>
          some ⟨.rat, SourceHasType.multiplyRat leftTyped rightTyped⟩
      | some ⟨.gaussianRat, leftTyped⟩, some ⟨.gaussianRat, rightTyped⟩ =>
          some ⟨.gaussianRat, SourceHasType.multiplyGaussianRat leftTyped rightTyped⟩
      | _, _ => none
  | .equal left right =>
      match inferSourceTypeWithEvidence context left,
          inferSourceTypeWithEvidence context right with
      | some ⟨.rat, leftTyped⟩, some ⟨.rat, rightTyped⟩ =>
          some ⟨.bool, SourceHasType.equalRat leftTyped rightTyped⟩
      | some ⟨.gaussianRat, leftTyped⟩, some ⟨.gaussianRat, rightTyped⟩ =>
          some ⟨.bool, SourceHasType.equalGaussianRat leftTyped rightTyped⟩
      | some ⟨.bool, leftTyped⟩, some ⟨.bool, rightTyped⟩ =>
          some ⟨.bool, SourceHasType.equalBool leftTyped rightTyped⟩
      | _, _ => none
  | .lambda parameter domain body =>
      match inferSourceTypeWithEvidence
          (extendSource context parameter domain) body with
      | some bodyTyped =>
          some ⟨.function domain bodyTyped.inferredType,
            SourceHasType.lambda context parameter domain bodyTyped.derivation⟩
      | none => none
  | .apply function argument =>
      match inferSourceTypeWithEvidence context function with
      | some ⟨.function domain codomain, functionTyped⟩ =>
          match inferSourceTypeWithEvidence context argument with
          | some argumentTyped =>
              if typeEq : argumentTyped.inferredType = domain then
                have argumentTypedAtDomain :
                    SourceHasType context argument domain := by
                  cases typeEq
                  exact argumentTyped.derivation
                some ⟨codomain,
                  SourceHasType.apply functionTyped argumentTypedAtDomain⟩
              else
                none
          | none => none
      | some ⟨.rat, _⟩ => none
      | some ⟨.gaussianRat, _⟩ => none
      | some ⟨.bool, _⟩ => none
      | none => none
  | .letIn name annotation value body =>
      match inferSourceTypeWithEvidence context value with
      | some valueTyped =>
          if typeEq : valueTyped.inferredType = annotation then
            have valueTypedAtAnnotation :
                SourceHasType context value annotation := by
              cases typeEq
              exact valueTyped.derivation
            match inferSourceTypeWithEvidence
                (extendSource context name annotation) body with
            | some bodyTyped =>
                some ⟨bodyTyped.inferredType,
                  SourceHasType.letIn context name annotation
                    valueTypedAtAnnotation bodyTyped.derivation⟩
            | none => none
          else
            none
      | none => none

/-- Check an expression against a prescribed source type. -/
def sourceExpressionTypingCheck
    (context : SourceContext) (expression : SourceExpr)
    (expected : SourceType) : Bool :=
  match inferSourceTypeWithEvidence context expression with
  | some result => decide (result.inferredType = expected)
  | none => false

/-- Every successful executable type check yields a declarative typing proof. -/
theorem sourceExpressionTypingCheck_sound
    {context : SourceContext} {expression : SourceExpr} {expected : SourceType}
    (checked : sourceExpressionTypingCheck context expression expected = true) :
    SourceHasType context expression expected := by
  cases inferred : inferSourceTypeWithEvidence context expression with
  | none =>
      simp [sourceExpressionTypingCheck, inferred] at checked
  | some result =>
      have typeEq : result.inferredType = expected := by
        apply of_decide_eq_true
        simpa [sourceExpressionTypingCheck, inferred] using checked
      cases typeEq
      exact result.derivation

/--
A resolved identifier occurs freely in an expression. Bound lambda and
non-recursive let names are excluded from their bodies, while a let initializer
remains in the outer scope.
-/
inductive SourceUses : Name → SourceExpr → Prop where
  | lookup (name : Name) : SourceUses name (.variable name)
  | addLeft {name : Name} {left right : SourceExpr}
      (used : SourceUses name left) : SourceUses name (.add left right)
  | addRight {name : Name} {left right : SourceExpr}
      (used : SourceUses name right) : SourceUses name (.add left right)
  | multiplyLeft {name : Name} {left right : SourceExpr}
      (used : SourceUses name left) : SourceUses name (.multiply left right)
  | multiplyRight {name : Name} {left right : SourceExpr}
      (used : SourceUses name right) : SourceUses name (.multiply left right)
  | equalLeft {name : Name} {left right : SourceExpr}
      (used : SourceUses name left) : SourceUses name (.equal left right)
  | equalRight {name : Name} {left right : SourceExpr}
      (used : SourceUses name right) : SourceUses name (.equal left right)
  | applyFunction {name : Name} {function argument : SourceExpr}
      (used : SourceUses name function) : SourceUses name (.apply function argument)
  | applyArgument {name : Name} {function argument : SourceExpr}
      (used : SourceUses name argument) : SourceUses name (.apply function argument)
  | lambdaBody {name parameter : Name} {domain : SourceType} {body : SourceExpr}
      (different : name ≠ parameter)
      (used : SourceUses name body) :
      SourceUses name (.lambda parameter domain body)
  | letValue {name binder : Name} {annotation : SourceType}
      {value body : SourceExpr}
      (used : SourceUses name value) :
      SourceUses name (.letIn binder annotation value body)
  | letBody {name binder : Name} {annotation : SourceType}
      {value body : SourceExpr}
      (different : name ≠ binder)
      (used : SourceUses name body) :
      SourceUses name (.letIn binder annotation value body)

/--
Typing is invariant under changes to bindings that do not occur freely in the
expression. This is the context-transfer lemma used to move an initializer's
typing derivation from the completed module context to its earlier-dependency
prior.
-/
theorem sourceTyping_context_congr
    {source target : SourceContext} {expression : SourceExpr} {type : SourceType}
    (typed : SourceHasType source expression type)
    (agreement :
      ∀ name, SourceUses name expression → target name = source name) :
    SourceHasType target expression type := by
  induction typed generalizing target with
  | rational context value =>
      exact SourceHasType.rational target value
  | boolean context value =>
      exact SourceHasType.boolean target value
  | lookup context name type resolved =>
      exact SourceHasType.lookup target name type
        ((agreement name (SourceUses.lookup name)).trans resolved)
  | addRat leftTyped rightTyped ihLeft ihRight =>
      exact SourceHasType.addRat
        (ihLeft (fun name used => agreement name (SourceUses.addLeft used)))
        (ihRight (fun name used => agreement name (SourceUses.addRight used)))
  | addGaussianRat leftTyped rightTyped ihLeft ihRight =>
      exact SourceHasType.addGaussianRat
        (ihLeft (fun name used => agreement name (SourceUses.addLeft used)))
        (ihRight (fun name used => agreement name (SourceUses.addRight used)))
  | multiplyRat leftTyped rightTyped ihLeft ihRight =>
      exact SourceHasType.multiplyRat
        (ihLeft (fun name used => agreement name (SourceUses.multiplyLeft used)))
        (ihRight (fun name used => agreement name (SourceUses.multiplyRight used)))
  | multiplyGaussianRat leftTyped rightTyped ihLeft ihRight =>
      exact SourceHasType.multiplyGaussianRat
        (ihLeft (fun name used => agreement name (SourceUses.multiplyLeft used)))
        (ihRight (fun name used => agreement name (SourceUses.multiplyRight used)))
  | equalRat leftTyped rightTyped ihLeft ihRight =>
      exact SourceHasType.equalRat
        (ihLeft (fun name used => agreement name (SourceUses.equalLeft used)))
        (ihRight (fun name used => agreement name (SourceUses.equalRight used)))
  | equalGaussianRat leftTyped rightTyped ihLeft ihRight =>
      exact SourceHasType.equalGaussianRat
        (ihLeft (fun name used => agreement name (SourceUses.equalLeft used)))
        (ihRight (fun name used => agreement name (SourceUses.equalRight used)))
  | equalBool leftTyped rightTyped ihLeft ihRight =>
      exact SourceHasType.equalBool
        (ihLeft (fun name used => agreement name (SourceUses.equalLeft used)))
        (ihRight (fun name used => agreement name (SourceUses.equalRight used)))
  | lambda context parameter domain bodyTyped ih =>
      apply SourceHasType.lambda
      exact ih (by
        intro name used
        by_cases same : name = parameter
        · subst name
          simp [extendSource]
        · have outer := agreement name (SourceUses.lambdaBody same used)
          simpa [extendSource, same] using outer
      )
  | apply functionTyped argumentTyped ihFunction ihArgument =>
      exact SourceHasType.apply
        (ihFunction
          (fun name used => agreement name (SourceUses.applyFunction used)))
        (ihArgument
          (fun name used => agreement name (SourceUses.applyArgument used)))
  | letIn context name annotation valueTyped bodyTyped ihValue ihBody =>
      apply SourceHasType.letIn
      · exact ihValue
          (fun candidate used => agreement candidate (SourceUses.letValue used))
      · exact ihBody (by
          intro candidate used
          by_cases same : candidate = name
          · subst candidate
            simp [extendSource]
          · have outer := agreement candidate (SourceUses.letBody same used)
            simpa [extendSource, same] using outer
      )

/-- Typing rules for the corresponding core-term fragment. -/
inductive CoreHasType : CoreContext → CoreTerm → CoreType → Prop where
  | rational (context : CoreContext) (value : Rat) :
      CoreHasType context (.rational value) .rat
  | boolean (context : CoreContext) (value : Bool) :
      CoreHasType context (.boolean value) .bool
  | variable (context : CoreContext) (name : Name) (type : CoreType)
      (resolved : context name = some type) :
      CoreHasType context (.variable name) type
  | addRat {context : CoreContext} {left right : CoreTerm}
      (leftTyped : CoreHasType context left .rat)
      (rightTyped : CoreHasType context right .rat) :
      CoreHasType context (.add left right) .rat
  | addGaussianRat {context : CoreContext} {left right : CoreTerm}
      (leftTyped : CoreHasType context left .gaussianRat)
      (rightTyped : CoreHasType context right .gaussianRat) :
      CoreHasType context (.add left right) .gaussianRat
  | multiplyRat {context : CoreContext} {left right : CoreTerm}
      (leftTyped : CoreHasType context left .rat)
      (rightTyped : CoreHasType context right .rat) :
      CoreHasType context (.multiply left right) .rat
  | multiplyGaussianRat {context : CoreContext} {left right : CoreTerm}
      (leftTyped : CoreHasType context left .gaussianRat)
      (rightTyped : CoreHasType context right .gaussianRat) :
      CoreHasType context (.multiply left right) .gaussianRat
  | equalRat {context : CoreContext} {left right : CoreTerm}
      (leftTyped : CoreHasType context left .rat)
      (rightTyped : CoreHasType context right .rat) :
      CoreHasType context (.equal left right) .bool
  | equalGaussianRat {context : CoreContext} {left right : CoreTerm}
      (leftTyped : CoreHasType context left .gaussianRat)
      (rightTyped : CoreHasType context right .gaussianRat) :
      CoreHasType context (.equal left right) .bool
  | equalBool {context : CoreContext} {left right : CoreTerm}
      (leftTyped : CoreHasType context left .bool)
      (rightTyped : CoreHasType context right .bool) :
      CoreHasType context (.equal left right) .bool
  | lambda (context : CoreContext) (parameter : Name) (domain : CoreType)
      {body : CoreTerm} {codomain : CoreType}
      (bodyTyped :
        CoreHasType (extendCore context parameter domain) body codomain) :
      CoreHasType context (.lambda parameter domain body)
        (.function domain codomain)
  | apply {context : CoreContext} {function argument : CoreTerm}
      {domain codomain : CoreType}
      (functionTyped : CoreHasType context function (.function domain codomain))
      (argumentTyped : CoreHasType context argument domain) :
      CoreHasType context (.apply function argument) codomain
  | letIn (context : CoreContext) (name : Name)
      {value body : CoreTerm} {bound result : CoreType}
      (valueTyped : CoreHasType context value bound)
      (bodyTyped :
        CoreHasType (extendCore context name bound) body result) :
      CoreHasType context (.letIn name value body) result

/--
Expression typing preservation. Context agreement is the explicit interface
to name resolution: source and core contexts use the same internal identifiers
and the core context stores the translated source type.
-/
theorem lower_preserves_typing
    {source : SourceContext} {expression : SourceExpr} {type : SourceType}
    (typed : SourceHasType source expression type)
    {core : CoreContext}
    (agreement : ContextAgreement source core) :
    CoreHasType core (lower expression) (lowerType type) := by
  induction typed generalizing core with
  | rational context value =>
      exact CoreHasType.rational core value
  | boolean context value =>
      exact CoreHasType.boolean core value
  | lookup context name type resolved =>
      exact CoreHasType.variable core name (lowerType type)
        (agreement name type resolved)
  | addRat leftTyped rightTyped ihLeft ihRight =>
      exact CoreHasType.addRat (ihLeft agreement) (ihRight agreement)
  | addGaussianRat leftTyped rightTyped ihLeft ihRight =>
      exact CoreHasType.addGaussianRat (ihLeft agreement) (ihRight agreement)
  | multiplyRat leftTyped rightTyped ihLeft ihRight =>
      exact CoreHasType.multiplyRat (ihLeft agreement) (ihRight agreement)
  | multiplyGaussianRat leftTyped rightTyped ihLeft ihRight =>
      exact CoreHasType.multiplyGaussianRat (ihLeft agreement) (ihRight agreement)
  | equalRat leftTyped rightTyped ihLeft ihRight =>
      exact CoreHasType.equalRat (ihLeft agreement) (ihRight agreement)
  | equalGaussianRat leftTyped rightTyped ihLeft ihRight =>
      exact CoreHasType.equalGaussianRat (ihLeft agreement) (ihRight agreement)
  | equalBool leftTyped rightTyped ihLeft ihRight =>
      exact CoreHasType.equalBool (ihLeft agreement) (ihRight agreement)
  | lambda context parameter domain bodyTyped ih =>
      apply CoreHasType.lambda
      exact ih (contextAgreement_extend agreement parameter domain)
  | apply functionTyped argumentTyped ihFunction ihArgument =>
      exact CoreHasType.apply (ihFunction agreement) (ihArgument agreement)
  | letIn context name annotation valueTyped bodyTyped ihValue ihBody =>
      apply CoreHasType.letIn
      · exact ihValue agreement
      · exact ihBody (contextAgreement_extend agreement name annotation)

/-- A top-level declaration after name resolution has assigned its stable internal identifier. -/
structure SourceDeclaration where
  name : Name
  type : SourceType
  value : SourceExpr
  deriving DecidableEq

/-- The source context after a sequence of declarations is introduced. -/
def extendSourceDeclarations (context : SourceContext) :
    List SourceDeclaration → SourceContext
  | [] => context
  | declaration :: rest =>
      extendSourceDeclarations
        (extendSource context declaration.name declaration.type) rest

/--
Every initializer is typed in the environment containing exactly the earlier
declarations. This relation is the typing invariant consumed by let lowering.
-/
inductive SourceDeclarationsTyped : SourceContext → List SourceDeclaration → Prop where
  | nil (context : SourceContext) :
      SourceDeclarationsTyped context []
  | cons {context : SourceContext} {declaration : SourceDeclaration}
      {rest : List SourceDeclaration}
      (valueTyped :
        SourceHasType context declaration.value declaration.type)
      (restTyped :
        SourceDeclarationsTyped
          (extendSource context declaration.name declaration.type) rest) :
      SourceDeclarationsTyped context (declaration :: rest)


/--
Executable checker for dependency-ordered declarations. Each initializer is
checked in the context of external imports and earlier declarations, and its
binding is added only after the initializer has passed.
-/
def checkSourceDeclarationsTyped (context : SourceContext) :
    List SourceDeclaration → Bool
  | [] => true
  | declaration :: rest =>
      sourceExpressionTypingCheck context declaration.value declaration.type &&
        checkSourceDeclarationsTyped
          (extendSource context declaration.name declaration.type) rest

/-- Successful declaration checking yields the complete prefix-typing derivation. -/
theorem checkSourceDeclarationsTyped_sound
    {context : SourceContext} {declarations : List SourceDeclaration}
    (checked : checkSourceDeclarationsTyped context declarations = true) :
    SourceDeclarationsTyped context declarations := by
  induction declarations generalizing context with
  | nil =>
      exact SourceDeclarationsTyped.nil context
  | cons declaration rest ih =>
      simp only [checkSourceDeclarationsTyped, Bool.and_eq_true] at checked
      exact SourceDeclarationsTyped.cons
        (sourceExpressionTypingCheck_sound checked.1)
        (ih checked.2)

/-- A pointwise inclusion between the currently visible and completed contexts. -/
def SourceSubcontext (small large : SourceContext) : Prop :=
  ∀ name type, small name = some type → large name = some type


example : SourceUses 8
    (.lambda 7 .rat (.add (.variable 7) (.variable 8))) :=
  SourceUses.lambdaBody (by decide)
    (SourceUses.addRight (SourceUses.lookup 8))

example : SourceUses 8
    (.letIn 7 .rat (.variable 8) (.variable 7)) :=
  SourceUses.letValue (SourceUses.lookup 8)

example : ¬ SourceUses 7 (.lambda 7 .rat (.variable 7)) := by
  intro used
  cases used with
  | lambdaBody different _ => exact different rfl

/--
A dependency-ordered declaration sequence. Each declaration introduces a
fresh binding, every free identifier in its initializer is available in the
current context, and every initializer is typed in the completed context.
The final context is reached only by extending the current context with the
declarations in this order.
-/
inductive SourceDeclarationsOrdered :
    SourceContext → SourceContext → List SourceDeclaration → Prop where
  | nil (context : SourceContext) :
      SourceDeclarationsOrdered context context []
  | cons {prior final : SourceContext} {declaration : SourceDeclaration}
      {rest : List SourceDeclaration}
      (fresh : prior declaration.name = none)
      (dependenciesEarlier :
        ∀ dependency, SourceUses dependency declaration.value →
          ∃ dependencyType, prior dependency = some dependencyType)
      (valueTyped :
        SourceHasType final declaration.value declaration.type)
      (restOrdered :
        SourceDeclarationsOrdered
          (extendSource prior declaration.name declaration.type) final rest) :
      SourceDeclarationsOrdered prior final (declaration :: rest)

/--
Every partial context in a dependency-ordered sequence is included in its
completed context. This follows from fresh declaration identifiers and the
recursive extension structure; it is not supplied as a separate premise.
-/
theorem ordered_context_included
    {prior final : SourceContext} {declarations : List SourceDeclaration}
    (ordered : SourceDeclarationsOrdered prior final declarations) :
    SourceSubcontext prior final := by
  induction ordered with
  | nil context =>
      intro name type resolved
      exact resolved
  | @cons prior final declaration rest fresh dependenciesEarlier
      valueTyped restOrdered ih =>
      intro name type resolved
      have extendedResolved :
          extendSource prior declaration.name declaration.type name = some type := by
        by_cases same : name = declaration.name
        · subst name
          rw [fresh] at resolved
          cases resolved
        · simpa [extendSource, same] using resolved
      exact ih name type extendedResolved

/--
The free-variable dependency condition transfers each initializer's completed
context typing to the current context in which the declaration is evaluated.
-/
theorem ordered_declarations_are_typed
    {prior final : SourceContext} {declarations : List SourceDeclaration}
    (ordered : SourceDeclarationsOrdered prior final declarations) :
    SourceDeclarationsTyped prior declarations := by
  induction ordered with
  | nil context =>
      exact SourceDeclarationsTyped.nil context
  | @cons prior final declaration rest fresh dependenciesEarlier
      valueTyped restOrdered ih =>
      have priorIncluded : SourceSubcontext prior final :=
        ordered_context_included
          (SourceDeclarationsOrdered.cons fresh dependenciesEarlier valueTyped restOrdered)
      have valueTypedPrior :
          SourceHasType prior declaration.value declaration.type := by
        apply sourceTyping_context_congr valueTyped
        intro dependency used
        obtain ⟨dependencyType, inPrior⟩ :=
          dependenciesEarlier dependency used
        have inFinal := priorIncluded dependency dependencyType inPrior
        exact inPrior.trans inFinal.symm
      exact SourceDeclarationsTyped.cons valueTypedPrior ih

/-- The completed context is exactly the result of introducing the ordered list. -/
theorem ordered_declarations_final_context
    {prior final : SourceContext} {declarations : List SourceDeclaration}
    (ordered : SourceDeclarationsOrdered prior final declarations) :
    extendSourceDeclarations prior declarations = final := by
  induction ordered with
  | nil context =>
      rfl
  | @cons prior final declaration rest fresh dependenciesEarlier
      valueTyped restOrdered ih =>
      exact ih

/-- Lower an ordered declaration sequence to nested non-recursive source lets. -/
def lowerDeclarations : List SourceDeclaration → SourceExpr → SourceExpr
  | [], body => body
  | declaration :: rest, body =>
      .letIn declaration.name declaration.type declaration.value
        (lowerDeclarations rest body)


/--
Type preservation for a dependency-ordered declaration sequence. The
sequence is already name-resolved and its initializers are typed against all
preceding declarations. This models the compiler's final nested-let lowering;
it does not prove the Python resolver or its topological sort.
-/
theorem lower_declarations_preserves_typing
    {source : SourceContext} {declarations : List SourceDeclaration}
    (declarationsTyped : SourceDeclarationsTyped source declarations)
    {body : SourceExpr} {resultType : SourceType}
    (bodyTyped :
      SourceHasType (extendSourceDeclarations source declarations)
        body resultType)
    {core : CoreContext}
    (agreement : ContextAgreement source core) :
    CoreHasType core (lower (lowerDeclarations declarations body))
      (lowerType resultType) := by
  induction declarationsTyped generalizing body resultType core with
  | nil context =>
      exact lower_preserves_typing bodyTyped agreement
  | @cons context declaration rest valueTyped restTyped ih =>
      exact CoreHasType.letIn core declaration.name
        (lower_preserves_typing valueTyped agreement)
        (ih bodyTyped
          (contextAgreement_extend agreement declaration.name declaration.type))

/--
Type preservation for a dependency-ordered declaration sequence. The
sequence is already name-resolved and its initializers are typed against all
preceding declarations. This models the compiler's final nested-let lowering;
it does not prove the Python resolver or its topological sort.
-/
theorem lower_ordered_declarations_preserves_typing
    {source final : SourceContext} {declarations : List SourceDeclaration}
    (ordered : SourceDeclarationsOrdered source final declarations)
    {body : SourceExpr} {resultType : SourceType}
    (bodyTyped : SourceHasType final body resultType)
    {core : CoreContext}
    (agreement : ContextAgreement source core) :
    CoreHasType core (lower (lowerDeclarations declarations body))
      (lowerType resultType) := by
  have declarationsTyped := ordered_declarations_are_typed ordered
  have bodyTypedPrefix :
      SourceHasType (extendSourceDeclarations source declarations) body resultType := by
    rw [ordered_declarations_final_context ordered]
    exact bodyTyped
  exact lower_declarations_preserves_typing declarationsTyped bodyTypedPrefix agreement



/-- Pointwise lowering of a source typing context to its core counterpart. -/
def lowerContext (source : SourceContext) : CoreContext :=
  fun name => (source name).map lowerType

/-- Every source binding is represented at its structurally lowered core type. -/
theorem lowerContext_agreement (source : SourceContext) :
    ContextAgreement source (lowerContext source) := by
  intro name type resolved
  simp [lowerContext, resolved]

/--
A dependency-ordered, already typed source program lowers to a core term with
the same translated result type. Unlike the generic preservation theorem, this
entry point constructs its core context directly from the source context.
-/
theorem lower_typed_program_preserves_typing
    {source : SourceContext} {declarations : List SourceDeclaration}
    (declarationsTyped : SourceDeclarationsTyped source declarations)
    {body : SourceExpr} {resultType : SourceType}
    (bodyTyped :
      SourceHasType (extendSourceDeclarations source declarations)
        body resultType) :
    CoreHasType (lowerContext source)
      (lower (lowerDeclarations declarations body))
      (lowerType resultType) :=
  lower_declarations_preserves_typing declarationsTyped bodyTyped
    (lowerContext_agreement source)

end SourcePreservation
end Arithion
