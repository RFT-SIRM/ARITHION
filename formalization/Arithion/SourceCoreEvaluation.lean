import Arithion.SourcePreservation

namespace Arithion
namespace SourceCoreEvaluation

open SourcePreservation

-- Runtime values for the resolved source and core expression fragments.
inductive SourceValue : Type where
  | rational : Rat → SourceValue
  | gaussian : Rat → Rat → SourceValue
  | boolean : Bool → SourceValue
  | closure :
      Name → SourceType → SourceExpr →
        List (Name × SourceValue) → SourceValue

/-- Corresponding runtime values for the core expression fragment. -/
inductive CoreValue : Type where
  | rational : Rat → CoreValue
  | gaussian : Rat → Rat → CoreValue
  | boolean : Bool → CoreValue
  | closure :
      Name → CoreType → CoreTerm →
        List (Name × CoreValue) → CoreValue

-- Correspondence between closures and their captured environments.
mutual
  inductive ValueCorrespondence : SourceValue → CoreValue → Prop where
    | rational (value : Rat) :
        ValueCorrespondence (.rational value) (.rational value)
    | gaussian (real imaginary : Rat) :
        ValueCorrespondence (.gaussian real imaginary)
          (.gaussian real imaginary)
    | boolean (value : Bool) :
        ValueCorrespondence (.boolean value) (.boolean value)
    | closure (parameter : Name) (domain : SourceType)
        (body : SourceExpr)
        (sourceEnvironment : List (Name × SourceValue))
        (coreEnvironment : List (Name × CoreValue))
        (environmentsCorrespond : EnvironmentCorrespondence
          sourceEnvironment coreEnvironment) :
        ValueCorrespondence
          (.closure parameter domain body sourceEnvironment)
          (.closure parameter (lowerType domain) (lower body) coreEnvironment)

  -- Environment correspondence preserves binding order and identifiers.
  inductive EnvironmentCorrespondence :
      List (Name × SourceValue) → List (Name × CoreValue) → Prop where
    | nil : EnvironmentCorrespondence [] []
    | cons {name : Name} {sourceValue : SourceValue} {coreValue : CoreValue}
        {sourceTail : List (Name × SourceValue)}
        {coreTail : List (Name × CoreValue)}
        (valueCorresponds : ValueCorrespondence sourceValue coreValue)
        (tailCorresponds : EnvironmentCorrespondence sourceTail coreTail) :
        EnvironmentCorrespondence
          ((name, sourceValue) :: sourceTail)
          ((name, coreValue) :: coreTail)
end

abbrev SourceEnvironment := List (Name × SourceValue)
abbrev CoreEnvironment := List (Name × CoreValue)

/-- Lexical lookup uses the first matching binding, so inner scopes shadow outer scopes. -/
def lookupSourceEnvironment : SourceEnvironment → Name → Option SourceValue
  | [], _ => none
  | (candidate, value) :: rest, name =>
      if candidate = name then some value else lookupSourceEnvironment rest name

/-- Core lexical lookup has the same first-binding shadowing convention. -/
def lookupCoreEnvironment : CoreEnvironment → Name → Option CoreValue
  | [], _ => none
  | (candidate, value) :: rest, name =>
      if candidate = name then some value else lookupCoreEnvironment rest name

/-- Related environments resolve every source binding to a related core value. -/
theorem EnvironmentCorrespondence.lookup
    {sourceEnvironment : SourceEnvironment}
    {coreEnvironment : CoreEnvironment}
    (corresponds :
      EnvironmentCorrespondence sourceEnvironment coreEnvironment)
    {name : Name} {sourceValue : SourceValue}
    (found : lookupSourceEnvironment sourceEnvironment name = some sourceValue) :
    ∃ coreValue,
      lookupCoreEnvironment coreEnvironment name = some coreValue ∧
      ValueCorrespondence sourceValue coreValue := by
  induction sourceEnvironment generalizing coreEnvironment with
  | nil =>
      cases corresponds
      simp [lookupSourceEnvironment] at found
  | cons head tail ih =>
      cases head with
      | mk headName headValue =>
          cases corresponds with
          | @cons relatedName sourceHeadValue coreHeadValue sourceTail coreTail
              headCorresponds tailCorresponds =>
              by_cases same : headName = name
              · subst name
                simp [lookupSourceEnvironment] at found
                cases found
                exact ⟨coreHeadValue, by simp [lookupCoreEnvironment], headCorresponds⟩
              · have tailFound :
                    lookupSourceEnvironment tail name = some sourceValue := by
                  simpa [lookupSourceEnvironment, same] using found
                obtain ⟨coreValue, coreFound, valueCorresponds⟩ :=
                  ih tailCorresponds tailFound
                refine ⟨coreValue, ?_, valueCorresponds⟩
                simpa [lookupCoreEnvironment, same] using coreFound

/-- Big-step evaluation of the resolved source expression fragment. -/
inductive SourceEvaluates :
    SourceEnvironment → SourceExpr → SourceValue → Prop where
  | rational (environment : SourceEnvironment) (value : Rat) :
      SourceEvaluates environment (.rational value) (.rational value)
  | boolean (environment : SourceEnvironment) (value : Bool) :
      SourceEvaluates environment (.boolean value) (.boolean value)
  | lookup {environment : SourceEnvironment} {name : Name}
      {value : SourceValue}
      (resolved : lookupSourceEnvironment environment name = some value) :
      SourceEvaluates environment (.variable name) value
  | addRat {environment : SourceEnvironment} {left right : SourceExpr}
      {leftValue rightValue : Rat}
      (leftEvaluates : SourceEvaluates environment left (.rational leftValue))
      (rightEvaluates : SourceEvaluates environment right (.rational rightValue)) :
      SourceEvaluates environment (.add left right)
        (.rational (leftValue + rightValue))
  | addGaussian {environment : SourceEnvironment} {left right : SourceExpr}
      {leftReal leftImaginary rightReal rightImaginary : Rat}
      (leftEvaluates :
        SourceEvaluates environment left (.gaussian leftReal leftImaginary))
      (rightEvaluates :
        SourceEvaluates environment right (.gaussian rightReal rightImaginary)) :
      SourceEvaluates environment (.add left right)
        (.gaussian (leftReal + rightReal) (leftImaginary + rightImaginary))
  | multiplyRat {environment : SourceEnvironment} {left right : SourceExpr}
      {leftValue rightValue : Rat}
      (leftEvaluates : SourceEvaluates environment left (.rational leftValue))
      (rightEvaluates : SourceEvaluates environment right (.rational rightValue)) :
      SourceEvaluates environment (.multiply left right)
        (.rational (leftValue * rightValue))
  | multiplyGaussian {environment : SourceEnvironment} {left right : SourceExpr}
      {leftReal leftImaginary rightReal rightImaginary : Rat}
      (leftEvaluates :
        SourceEvaluates environment left (.gaussian leftReal leftImaginary))
      (rightEvaluates :
        SourceEvaluates environment right (.gaussian rightReal rightImaginary)) :
      SourceEvaluates environment (.multiply left right)
        (.gaussian
          (leftReal * rightReal - leftImaginary * rightImaginary)
          (leftReal * rightImaginary + leftImaginary * rightReal))
  | equalRat {environment : SourceEnvironment} {left right : SourceExpr}
      {leftValue rightValue : Rat}
      (leftEvaluates : SourceEvaluates environment left (.rational leftValue))
      (rightEvaluates : SourceEvaluates environment right (.rational rightValue)) :
      SourceEvaluates environment (.equal left right)
        (.boolean (decide (leftValue = rightValue)))
  | equalGaussian {environment : SourceEnvironment} {left right : SourceExpr}
      {leftReal leftImaginary rightReal rightImaginary : Rat}
      (leftEvaluates :
        SourceEvaluates environment left (.gaussian leftReal leftImaginary))
      (rightEvaluates :
        SourceEvaluates environment right (.gaussian rightReal rightImaginary)) :
      SourceEvaluates environment (.equal left right)
        (.boolean (decide
          ((leftReal, leftImaginary) = (rightReal, rightImaginary))))
  | equalBoolean {environment : SourceEnvironment} {left right : SourceExpr}
      {leftValue rightValue : Bool}
      (leftEvaluates : SourceEvaluates environment left (.boolean leftValue))
      (rightEvaluates : SourceEvaluates environment right (.boolean rightValue)) :
      SourceEvaluates environment (.equal left right)
        (.boolean (decide (leftValue = rightValue)))
  | lambda (environment : SourceEnvironment)
      (parameter : Name) (domain : SourceType) (body : SourceExpr) :
      SourceEvaluates environment (.lambda parameter domain body)
        (.closure parameter domain body environment)
  | apply {environment : SourceEnvironment} {function argument : SourceExpr}
      {parameter : Name} {domain : SourceType} {body : SourceExpr}
      {closureEnvironment : SourceEnvironment} {argumentValue result : SourceValue}
      (functionEvaluates :
        SourceEvaluates environment function
          (.closure parameter domain body closureEnvironment))
      (argumentEvaluates : SourceEvaluates environment argument argumentValue)
      (bodyEvaluates :
        SourceEvaluates ((parameter, argumentValue) :: closureEnvironment)
          body result) :
      SourceEvaluates environment (.apply function argument) result
  | letIn {environment : SourceEnvironment} {name : Name}
      {annotation : SourceType} {value body : SourceExpr}
      {boundValue result : SourceValue}
      (valueEvaluates : SourceEvaluates environment value boundValue)
      (bodyEvaluates : SourceEvaluates ((name, boundValue) :: environment) body result) :
      SourceEvaluates environment (.letIn name annotation value body) result

/-- Big-step evaluation of the corresponding core term fragment. -/
inductive CoreEvaluates :
    CoreEnvironment → CoreTerm → CoreValue → Prop where
  | rational (environment : CoreEnvironment) (value : Rat) :
      CoreEvaluates environment (.rational value) (.rational value)
  | boolean (environment : CoreEnvironment) (value : Bool) :
      CoreEvaluates environment (.boolean value) (.boolean value)
  | lookup {environment : CoreEnvironment} {name : Name}
      {value : CoreValue}
      (resolved : lookupCoreEnvironment environment name = some value) :
      CoreEvaluates environment (.variable name) value
  | addRat {environment : CoreEnvironment} {left right : CoreTerm}
      {leftValue rightValue : Rat}
      (leftEvaluates : CoreEvaluates environment left (.rational leftValue))
      (rightEvaluates : CoreEvaluates environment right (.rational rightValue)) :
      CoreEvaluates environment (.add left right)
        (.rational (leftValue + rightValue))
  | addGaussian {environment : CoreEnvironment} {left right : CoreTerm}
      {leftReal leftImaginary rightReal rightImaginary : Rat}
      (leftEvaluates :
        CoreEvaluates environment left (.gaussian leftReal leftImaginary))
      (rightEvaluates :
        CoreEvaluates environment right (.gaussian rightReal rightImaginary)) :
      CoreEvaluates environment (.add left right)
        (.gaussian (leftReal + rightReal) (leftImaginary + rightImaginary))
  | multiplyRat {environment : CoreEnvironment} {left right : CoreTerm}
      {leftValue rightValue : Rat}
      (leftEvaluates : CoreEvaluates environment left (.rational leftValue))
      (rightEvaluates : CoreEvaluates environment right (.rational rightValue)) :
      CoreEvaluates environment (.multiply left right)
        (.rational (leftValue * rightValue))
  | multiplyGaussian {environment : CoreEnvironment} {left right : CoreTerm}
      {leftReal leftImaginary rightReal rightImaginary : Rat}
      (leftEvaluates :
        CoreEvaluates environment left (.gaussian leftReal leftImaginary))
      (rightEvaluates :
        CoreEvaluates environment right (.gaussian rightReal rightImaginary)) :
      CoreEvaluates environment (.multiply left right)
        (.gaussian
          (leftReal * rightReal - leftImaginary * rightImaginary)
          (leftReal * rightImaginary + leftImaginary * rightReal))
  | equalRat {environment : CoreEnvironment} {left right : CoreTerm}
      {leftValue rightValue : Rat}
      (leftEvaluates : CoreEvaluates environment left (.rational leftValue))
      (rightEvaluates : CoreEvaluates environment right (.rational rightValue)) :
      CoreEvaluates environment (.equal left right)
        (.boolean (decide (leftValue = rightValue)))
  | equalGaussian {environment : CoreEnvironment} {left right : CoreTerm}
      {leftReal leftImaginary rightReal rightImaginary : Rat}
      (leftEvaluates :
        CoreEvaluates environment left (.gaussian leftReal leftImaginary))
      (rightEvaluates :
        CoreEvaluates environment right (.gaussian rightReal rightImaginary)) :
      CoreEvaluates environment (.equal left right)
        (.boolean (decide
          ((leftReal, leftImaginary) = (rightReal, rightImaginary))))
  | equalBoolean {environment : CoreEnvironment} {left right : CoreTerm}
      {leftValue rightValue : Bool}
      (leftEvaluates : CoreEvaluates environment left (.boolean leftValue))
      (rightEvaluates : CoreEvaluates environment right (.boolean rightValue)) :
      CoreEvaluates environment (.equal left right)
        (.boolean (decide (leftValue = rightValue)))
  | lambda (environment : CoreEnvironment)
      (parameter : Name) (domain : CoreType) (body : CoreTerm) :
      CoreEvaluates environment (.lambda parameter domain body)
        (.closure parameter domain body environment)
  | apply {environment : CoreEnvironment} {function argument : CoreTerm}
      {parameter : Name} {domain : CoreType} {body : CoreTerm}
      {closureEnvironment : CoreEnvironment} {argumentValue result : CoreValue}
      (functionEvaluates :
        CoreEvaluates environment function
          (.closure parameter domain body closureEnvironment))
      (argumentEvaluates : CoreEvaluates environment argument argumentValue)
      (bodyEvaluates :
        CoreEvaluates ((parameter, argumentValue) :: closureEnvironment)
          body result) :
      CoreEvaluates environment (.apply function argument) result
  | letIn {environment : CoreEnvironment} {name : Name}
      {value body : CoreTerm} {boundValue result : CoreValue}
      (valueEvaluates : CoreEvaluates environment value boundValue)
      (bodyEvaluates : CoreEvaluates ((name, boundValue) :: environment) body result) :
      CoreEvaluates environment (.letIn name value body) result

/--
Evaluation is preserved by source-to-core lowering. The result value is related
structurally to the source result, including closures with corresponding
captured environments; equality is interpreted only on Rat, GaussianRat, and
Bool values, never on functions.
-/
theorem lower_preserves_evaluation
    {sourceEnvironment : SourceEnvironment}
    {coreEnvironment : CoreEnvironment}
    {expression : SourceExpr} {sourceValue : SourceValue}
    (environmentsCorrespond :
      EnvironmentCorrespondence sourceEnvironment coreEnvironment)
    (evaluates : SourceEvaluates sourceEnvironment expression sourceValue) :
    ∃ coreValue,
      CoreEvaluates coreEnvironment (lower expression) coreValue ∧
      ValueCorrespondence sourceValue coreValue := by
  induction evaluates generalizing coreEnvironment with
  | rational environment value =>
      exact ⟨.rational value, CoreEvaluates.rational coreEnvironment value,
        ValueCorrespondence.rational value⟩
  | boolean environment value =>
      exact ⟨.boolean value, CoreEvaluates.boolean coreEnvironment value,
        ValueCorrespondence.boolean value⟩
  | lookup resolved =>
      obtain ⟨coreValue, coreResolved, valueCorresponds⟩ :=
        EnvironmentCorrespondence.lookup environmentsCorrespond resolved
      exact ⟨coreValue, CoreEvaluates.lookup coreResolved, valueCorresponds⟩
  | addRat leftEvaluates rightEvaluates ihLeft ihRight =>
      obtain ⟨leftCore, leftCoreEval, leftCorresponds⟩ :=
        ihLeft environmentsCorrespond
      obtain ⟨rightCore, rightCoreEval, rightCorresponds⟩ :=
        ihRight environmentsCorrespond
      cases leftCorresponds
      cases rightCorresponds
      exact ⟨.rational _, CoreEvaluates.addRat leftCoreEval rightCoreEval,
        ValueCorrespondence.rational _⟩
  | addGaussian leftEvaluates rightEvaluates ihLeft ihRight =>
      obtain ⟨leftCore, leftCoreEval, leftCorresponds⟩ :=
        ihLeft environmentsCorrespond
      obtain ⟨rightCore, rightCoreEval, rightCorresponds⟩ :=
        ihRight environmentsCorrespond
      cases leftCorresponds
      cases rightCorresponds
      exact ⟨.gaussian _ _, CoreEvaluates.addGaussian leftCoreEval rightCoreEval,
        ValueCorrespondence.gaussian _ _⟩
  | multiplyRat leftEvaluates rightEvaluates ihLeft ihRight =>
      obtain ⟨leftCore, leftCoreEval, leftCorresponds⟩ :=
        ihLeft environmentsCorrespond
      obtain ⟨rightCore, rightCoreEval, rightCorresponds⟩ :=
        ihRight environmentsCorrespond
      cases leftCorresponds
      cases rightCorresponds
      exact ⟨.rational _, CoreEvaluates.multiplyRat leftCoreEval rightCoreEval,
        ValueCorrespondence.rational _⟩
  | multiplyGaussian leftEvaluates rightEvaluates ihLeft ihRight =>
      obtain ⟨leftCore, leftCoreEval, leftCorresponds⟩ :=
        ihLeft environmentsCorrespond
      obtain ⟨rightCore, rightCoreEval, rightCorresponds⟩ :=
        ihRight environmentsCorrespond
      cases leftCorresponds
      cases rightCorresponds
      exact ⟨.gaussian _ _, CoreEvaluates.multiplyGaussian leftCoreEval rightCoreEval,
        ValueCorrespondence.gaussian _ _⟩
  | equalRat leftEvaluates rightEvaluates ihLeft ihRight =>
      obtain ⟨leftCore, leftCoreEval, leftCorresponds⟩ :=
        ihLeft environmentsCorrespond
      obtain ⟨rightCore, rightCoreEval, rightCorresponds⟩ :=
        ihRight environmentsCorrespond
      cases leftCorresponds
      cases rightCorresponds
      exact ⟨.boolean _, CoreEvaluates.equalRat leftCoreEval rightCoreEval,
        ValueCorrespondence.boolean _⟩
  | equalGaussian leftEvaluates rightEvaluates ihLeft ihRight =>
      obtain ⟨leftCore, leftCoreEval, leftCorresponds⟩ :=
        ihLeft environmentsCorrespond
      obtain ⟨rightCore, rightCoreEval, rightCorresponds⟩ :=
        ihRight environmentsCorrespond
      cases leftCorresponds
      cases rightCorresponds
      exact ⟨.boolean _, CoreEvaluates.equalGaussian leftCoreEval rightCoreEval,
        ValueCorrespondence.boolean _⟩
  | equalBoolean leftEvaluates rightEvaluates ihLeft ihRight =>
      obtain ⟨leftCore, leftCoreEval, leftCorresponds⟩ :=
        ihLeft environmentsCorrespond
      obtain ⟨rightCore, rightCoreEval, rightCorresponds⟩ :=
        ihRight environmentsCorrespond
      cases leftCorresponds
      cases rightCorresponds
      exact ⟨.boolean _, CoreEvaluates.equalBoolean leftCoreEval rightCoreEval,
        ValueCorrespondence.boolean _⟩
  | lambda environment parameter domain body =>
      exact ⟨.closure parameter (lowerType domain) (lower body) coreEnvironment,
        CoreEvaluates.lambda coreEnvironment parameter (lowerType domain) (lower body),
        ValueCorrespondence.closure parameter domain body environment coreEnvironment
          environmentsCorrespond⟩
  | apply functionEvaluates argumentEvaluates bodyEvaluates ihFunction ihArgument ihBody =>
      obtain ⟨functionCore, functionCoreEval, functionCorresponds⟩ :=
        ihFunction environmentsCorrespond
      obtain ⟨argumentCore, argumentCoreEval, argumentCorresponds⟩ :=
        ihArgument environmentsCorrespond
      cases functionCorresponds with
      | closure parameter domain body sourceClosureEnvironment coreClosureEnvironment
          closureEnvironmentsCorrespond =>
          obtain ⟨resultCore, bodyCoreEval, resultCorresponds⟩ :=
            ihBody (EnvironmentCorrespondence.cons argumentCorresponds
              closureEnvironmentsCorrespond)
          exact ⟨resultCore,
            CoreEvaluates.apply functionCoreEval argumentCoreEval bodyCoreEval,
            resultCorresponds⟩
  | letIn valueEvaluates bodyEvaluates ihValue ihBody =>
      obtain ⟨valueCore, valueCoreEval, valueCorresponds⟩ :=
        ihValue environmentsCorrespond
      obtain ⟨resultCore, bodyCoreEval, resultCorresponds⟩ :=
        ihBody (EnvironmentCorrespondence.cons valueCorresponds
          environmentsCorrespond)
      exact ⟨resultCore, CoreEvaluates.letIn valueCoreEval bodyCoreEval,
        resultCorresponds⟩

/-- A lambda/local-let example in which the local binder shadows its parameter. -/
private def shadowingApplication : SourceExpr :=
  .apply
    (.lambda 1 .rat
      (.letIn 1 .rat
        (.add (.variable 1) (.rational 2))
        (.variable 1)))
    (.rational 3)

private theorem shadowingApplication_evaluates :
    SourceEvaluates [] shadowingApplication
      (.rational ((3 : Rat) + 2)) := by
  unfold shadowingApplication
  apply SourceEvaluates.apply
  · exact SourceEvaluates.lambda [] 1 .rat
      (.letIn 1 .rat
        (.add (.variable 1) (.rational 2))
        (.variable 1))
  · exact SourceEvaluates.rational [] 3
  · apply SourceEvaluates.letIn
    · apply SourceEvaluates.addRat
      · exact SourceEvaluates.lookup
          (environment := [(1, SourceValue.rational 3)])
          (name := 1) (value := SourceValue.rational 3) rfl
      · exact SourceEvaluates.rational _ 2
    · exact SourceEvaluates.lookup
        (environment := [(1, SourceValue.rational (3 + 2)),
          (1, SourceValue.rational 3)])
        (name := 1) (value := SourceValue.rational (3 + 2)) rfl

example :
    ∃ coreValue,
      CoreEvaluates [] (lower shadowingApplication) coreValue ∧
      ValueCorrespondence (.rational ((3 : Rat) + 2)) coreValue :=
  lower_preserves_evaluation EnvironmentCorrespondence.nil
    shadowingApplication_evaluates

end SourceCoreEvaluation
end Arithion
