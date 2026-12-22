import Arithion.SourcePreservation

namespace Arithion
namespace ResolverCertificate

open SourcePreservation

def sourceFreeNames : SourceExpr → List Name
  | .rational _ => []
  | .boolean _ => []
  | .variable name => [name]
  | .add left right => sourceFreeNames left ++ sourceFreeNames right
  | .multiply left right => sourceFreeNames left ++ sourceFreeNames right
  | .equal left right => sourceFreeNames left ++ sourceFreeNames right
  | .lambda parameter _ body =>
      (sourceFreeNames body).filter (fun candidate => decide (candidate ≠ parameter))
  | .apply function argument => sourceFreeNames function ++ sourceFreeNames argument
  | .letIn binder _ value body =>
      sourceFreeNames value ++
        (sourceFreeNames body).filter (fun candidate => decide (candidate ≠ binder))

theorem mem_sourceFreeNames_iff_sourceUses (name : Name) (expression : SourceExpr) :
    name ∈ sourceFreeNames expression ↔ SourceUses name expression := by
  induction expression generalizing name with
  | rational value =>
      constructor
      · simp [sourceFreeNames]
      · intro used
        cases used
  | boolean value =>
      constructor
      · simp [sourceFreeNames]
      · intro used
        cases used
  | «variable» variableName =>
      constructor
      · intro member
        simp [sourceFreeNames] at member
        subst name
        exact SourceUses.lookup variableName
      · intro used
        cases used
        simp [sourceFreeNames]
  | add left right ihLeft ihRight =>
      simp only [sourceFreeNames, List.mem_append]
      constructor
      · rintro (leftMember | rightMember)
        · exact SourceUses.addLeft ((ihLeft name).mp leftMember)
        · exact SourceUses.addRight ((ihRight name).mp rightMember)
      · intro used
        cases used with
        | addLeft leftUsed =>
            exact Or.inl ((ihLeft name).mpr leftUsed)
        | addRight rightUsed =>
            exact Or.inr ((ihRight name).mpr rightUsed)
  | multiply left right ihLeft ihRight =>
      simp only [sourceFreeNames, List.mem_append]
      constructor
      · rintro (leftMember | rightMember)
        · exact SourceUses.multiplyLeft ((ihLeft name).mp leftMember)
        · exact SourceUses.multiplyRight ((ihRight name).mp rightMember)
      · intro used
        cases used with
        | multiplyLeft leftUsed =>
            exact Or.inl ((ihLeft name).mpr leftUsed)
        | multiplyRight rightUsed =>
            exact Or.inr ((ihRight name).mpr rightUsed)
  | equal left right ihLeft ihRight =>
      simp only [sourceFreeNames, List.mem_append]
      constructor
      · rintro (leftMember | rightMember)
        · exact SourceUses.equalLeft ((ihLeft name).mp leftMember)
        · exact SourceUses.equalRight ((ihRight name).mp rightMember)
      · intro used
        cases used with
        | equalLeft leftUsed =>
            exact Or.inl ((ihLeft name).mpr leftUsed)
        | equalRight rightUsed =>
            exact Or.inr ((ihRight name).mpr rightUsed)
  | lambda parameter domain body ihBody =>
      simp only [sourceFreeNames, List.mem_filter, decide_eq_true_eq]
      constructor
      · rintro ⟨bodyMember, notBound⟩
        exact SourceUses.lambdaBody notBound ((ihBody name).mp bodyMember)
      · intro used
        cases used with
        | lambdaBody different bodyUsed =>
            exact ⟨(ihBody name).mpr bodyUsed, different⟩
  | apply function argument ihFunction ihArgument =>
      simp only [sourceFreeNames, List.mem_append]
      constructor
      · rintro (functionMember | argumentMember)
        · exact SourceUses.applyFunction ((ihFunction name).mp functionMember)
        · exact SourceUses.applyArgument ((ihArgument name).mp argumentMember)
      · intro used
        cases used with
        | applyFunction functionUsed =>
            exact Or.inl ((ihFunction name).mpr functionUsed)
        | applyArgument argumentUsed =>
            exact Or.inr ((ihArgument name).mpr argumentUsed)
  | letIn binder annotation value body ihValue ihBody =>
      simp only [sourceFreeNames, List.mem_append, List.mem_filter, decide_eq_true_eq]
      constructor
      · rintro (valueMember | ⟨bodyMember, notBound⟩)
        · exact SourceUses.letValue ((ihValue name).mp valueMember)
        · exact SourceUses.letBody notBound ((ihBody name).mp bodyMember)
      · intro used
        cases used with
        | letValue valueUsed =>
            exact Or.inl ((ihValue name).mpr valueUsed)
        | letBody different bodyUsed =>
            exact Or.inr ⟨(ihBody name).mpr bodyUsed, different⟩

def allNamesAvailable (available : List Name) : List Name → Bool
  | [] => true
  | name :: rest =>
      decide (name ∈ available) && allNamesAvailable available rest

theorem allNamesAvailable_sound
    (available names : List Name)
    (checked : allNamesAvailable available names = true) :
    ∀ name, name ∈ names → name ∈ available := by
  induction names with
  | nil =>
      intro name member
      simp at member
  | cons head tail ih =>
      intro name member
      cases headChecked : decide (head ∈ available) with
      | false =>
          simp [allNamesAvailable, headChecked] at checked
      | true =>
          have tailChecked : allNamesAvailable available tail = true := by
            simpa [allNamesAvailable, headChecked] using checked
          rcases List.mem_cons.mp member with same | later
          · subst name
            simpa using headChecked
          · exact ih tailChecked name later

def sourceUsesAvailable (available : List Name) (expression : SourceExpr) : Bool :=
  allNamesAvailable available (sourceFreeNames expression)

theorem sourceUsesAvailable_sound
    {available : List Name} {expression : SourceExpr}
    (checked : sourceUsesAvailable available expression = true) :
    ∀ name, SourceUses name expression → name ∈ available := by
  intro name used
  have member : name ∈ sourceFreeNames expression :=
    (mem_sourceFreeNames_iff_sourceUses name expression).2 used
  exact allNamesAvailable_sound available (sourceFreeNames expression) checked name member


/--
A lexical environment lists bindings from nearest to outermost. The relation
records the first binding whose source spelling matches the occurrence.
-/
inductive NearestLexicalBinding (spelling : String) (identifier : Name) :
    List (String × Name) → Prop where
  | head {rest} :
      NearestLexicalBinding spelling identifier ((spelling, identifier) :: rest)
  | tail {candidate candidateId rest}
      (different : candidate ≠ spelling)
      (found : NearestLexicalBinding spelling identifier rest) :
      NearestLexicalBinding spelling identifier ((candidate, candidateId) :: rest)

/-- Return the ID of the nearest lexical binding with this source spelling. -/
def nearestLexicalName (spelling : String) :
    List (String × Name) → Option Name
  | [] => none
  | (candidate, identifier) :: rest =>
      if candidate = spelling then some identifier
      else nearestLexicalName spelling rest

theorem nearestLexicalName_sound
    {spelling : String} {lexical : List (String × Name)} {identifier : Name}
    (found : nearestLexicalName spelling lexical = some identifier) :
    NearestLexicalBinding spelling identifier lexical := by
  induction lexical with
  | nil =>
      simp [nearestLexicalName] at found
  | cons binding rest ih =>
      rcases binding with ⟨candidate, candidateId⟩
      by_cases sameHead : candidate = spelling
      · simp [nearestLexicalName, sameHead] at found
        subst identifier
        subst candidate
        exact NearestLexicalBinding.head
      · simp [nearestLexicalName, sameHead] at found
        exact NearestLexicalBinding.tail sameHead (ih found)

theorem nearestLexicalName_complete
    {spelling : String} {lexical : List (String × Name)} {identifier : Name}
    (nearest : NearestLexicalBinding spelling identifier lexical) :
    nearestLexicalName spelling lexical = some identifier := by
  cases nearest with
  | head =>
      simp [nearestLexicalName]
  | tail different found =>
      simp [nearestLexicalName, different, nearestLexicalName_complete found]

/--
The global candidates are already filtered by exact spelling and by the
current-module/direct-import namespace.
-/
inductive SourceNameResolution (spelling : String) (identifier : Name)
    (lexical : List (String × Name)) (visibleGlobalIds : List Name) : Prop where
  | lexical
      (nearest : NearestLexicalBinding spelling identifier lexical) :
      SourceNameResolution spelling identifier lexical visibleGlobalIds
  | global
      (noLexical : nearestLexicalName spelling lexical = none)
      (uniqueVisibleGlobal : visibleGlobalIds = [identifier]) :
      SourceNameResolution spelling identifier lexical visibleGlobalIds

/--
Resolve a spelling by nearest lexical binder first, then by exactly one
visible global candidate. Zero or multiple global candidates are rejected.
-/
def resolveSourceName (spelling : String)
    (lexical : List (String × Name)) (visibleGlobalIds : List Name) : Option Name :=
  match nearestLexicalName spelling lexical with
  | some identifier => some identifier
  | none =>
      match visibleGlobalIds with
      | [identifier] => some identifier
      | _ => none

theorem resolveSourceName_sound
    {spelling : String} {lexical : List (String × Name)}
    {visibleGlobalIds : List Name} {identifier : Name}
    (accepted : resolveSourceName spelling lexical visibleGlobalIds = some identifier) :
    SourceNameResolution spelling identifier lexical visibleGlobalIds := by
  unfold resolveSourceName at accepted
  cases nearest : nearestLexicalName spelling lexical with
  | some found =>
      have same : found = identifier := by
        simpa [nearest] using accepted
      subst identifier
      exact SourceNameResolution.lexical (nearestLexicalName_sound nearest)
  | none =>
      cases visibleGlobalIds with
      | nil =>
          simp [nearest] at accepted
      | cons visible rest =>
          cases rest with
          | nil =>
              have same : visible = identifier := by
                simpa [nearest] using accepted
              subst identifier
              exact SourceNameResolution.global nearest rfl
          | cons second remaining =>
              simp [nearest] at accepted

theorem resolveSourceName_complete
    {spelling : String} {lexical : List (String × Name)}
    {visibleGlobalIds : List Name} {identifier : Name}
    (resolved : SourceNameResolution spelling identifier lexical visibleGlobalIds) :
    resolveSourceName spelling lexical visibleGlobalIds = some identifier := by
  cases resolved with
  | lexical nearest =>
      simp [resolveSourceName, nearestLexicalName_complete nearest]
  | global noLexical uniqueVisibleGlobal =>
      simp [resolveSourceName, noLexical, uniqueVisibleGlobal]

/-- Check the supplied numeric ID against the resolved source spelling. -/
def sourceNameIdMatches (identifier : Name) : Option Name → Bool
  | none => false
  | some resolved => decide (identifier = resolved)

theorem sourceNameIdMatches_sound
    {spelling : String} {lexical : List (String × Name)}
    {visibleGlobalIds : List Name} {identifier : Name}
    (checked :
      sourceNameIdMatches identifier
        (resolveSourceName spelling lexical visibleGlobalIds) = true) :
    SourceNameResolution spelling identifier lexical visibleGlobalIds := by
  cases resolved : resolveSourceName spelling lexical visibleGlobalIds with
  | none =>
      simp [sourceNameIdMatches, resolved] at checked
  | some expected =>
      simp [sourceNameIdMatches, resolved] at checked
      subst identifier
      exact resolveSourceName_sound resolved

theorem sourceNameIdMatches_complete
    {spelling : String} {lexical : List (String × Name)}
    {visibleGlobalIds : List Name} {identifier : Name}
    (resolved : SourceNameResolution spelling identifier lexical visibleGlobalIds) :
    sourceNameIdMatches identifier
      (resolveSourceName spelling lexical visibleGlobalIds) = true := by
  rw [resolveSourceName_complete resolved]
  simp [sourceNameIdMatches]

example :
    nearestLexicalName "x" [("x", 7), ("x", 3)] = some 7 := by
  decide

example :
    resolveSourceName "x" [("x", 7), ("x", 3)] [11] = some 7 := by
  decide

example :
    resolveSourceName "global" [] [11] = some 11 := by
  decide

example :
    resolveSourceName "global" [] [11, 12] = none := by
  decide


def ContextDomain (context : SourceContext) (available : List Name) : Prop :=
  ∀ name, (∃ type, context name = some type) ↔ name ∈ available

theorem contextDomain_extend
    {context : SourceContext} {available : List Name}
    (domain : ContextDomain context available)
    (name : Name) (type : SourceType)
    (fresh : name ∉ available) :
    ContextDomain (extendSource context name type) (name :: available) := by
  intro candidate
  constructor
  · rintro ⟨candidateType, resolved⟩
    by_cases same : candidate = name
    · subst candidate
      exact List.mem_cons.mpr (Or.inl rfl)
    · have old : context candidate = some candidateType := by
        simpa [extendSource, same] using resolved
      exact List.mem_cons.mpr (Or.inr ((domain candidate).mp ⟨candidateType, old⟩))
  · intro member
    rcases List.mem_cons.mp member with same | previous
    · subst candidate
      exact ⟨type, by simp [extendSource]⟩
    · obtain ⟨candidateType, old⟩ := (domain candidate).mpr previous
      have different : candidate ≠ name := by
        intro equality
        subst candidate
        exact fresh previous
      exact ⟨candidateType, by simpa [extendSource, different] using old⟩

def checkOrderedFrom (available : List Name) :
    List SourceDeclaration → Bool
  | [] => true
  | declaration :: rest =>
      if declaration.name ∈ available then false
      else if sourceUsesAvailable available declaration.value then
        checkOrderedFrom (declaration.name :: available) rest
      else false

theorem checkOrderedFrom_sound
    {available : List Name} {declarations : List SourceDeclaration}
    {context : SourceContext}
    (domain : ContextDomain context available)
    (checked : checkOrderedFrom available declarations = true)
    (typed : ∀ declaration, declaration ∈ declarations →
      SourceHasType
        (extendSourceDeclarations context declarations)
        declaration.value declaration.type) :
    SourceDeclarationsOrdered context
      (extendSourceDeclarations context declarations) declarations := by
  induction declarations generalizing context available with
  | nil =>
      exact SourceDeclarationsOrdered.nil context
  | cons declaration rest ih =>
      by_cases freshAvailable : declaration.name ∈ available
      · simp [checkOrderedFrom, freshAvailable] at checked
      · cases usesChecked : sourceUsesAvailable available declaration.value with
        | false =>
            simp [checkOrderedFrom, freshAvailable, usesChecked] at checked
        | true =>
            have tailChecked :
                checkOrderedFrom (declaration.name :: available) rest = true := by
              simpa [checkOrderedFrom, freshAvailable, usesChecked] using checked
            have fresh : context declaration.name = none := by
              cases current : context declaration.name with
              | none => rfl
              | some type =>
                  have already : declaration.name ∈ available :=
                    (domain declaration.name).mp ⟨type, current⟩
                  exact False.elim (freshAvailable already)
            have dependencies :
                ∀ dependency, SourceUses dependency declaration.value →
                  ∃ dependencyType, context dependency = some dependencyType := by
              intro dependency used
              have member := sourceUsesAvailable_sound usesChecked dependency used
              exact (domain dependency).mpr member
            have restDomain :=
              contextDomain_extend domain declaration.name declaration.type freshAvailable
            have restTyped :
                ∀ item, item ∈ rest →
                  SourceHasType
                    (extendSourceDeclarations
                      (extendSource context declaration.name declaration.type) rest)
                    item.value item.type := by
              intro item member
              exact typed item (List.mem_cons_of_mem declaration member)
            have tail := ih restDomain tailChecked restTyped
            exact SourceDeclarationsOrdered.cons fresh dependencies
              (typed declaration (by simp)) tail

def dependencyEdgesFor
    (declarations : List SourceDeclaration)
    (dependent : SourceDeclaration) : List (Name × Name) :=
  declarations.filterMap fun dependency =>
    if dependency.name ∈ sourceFreeNames dependent.value then
      some (dependency.name, dependent.name)
    else
      none

def expectedDependencyEdges
    (declarations : List SourceDeclaration) : List (Name × Name) :=
  declarations.flatMap fun dependent =>
    dependencyEdgesFor declarations dependent

structure ResolverOrderCertificate where
  declaredNodes : List Name
  dependencyEdges : List (Name × Name)
  orderedDeclarations : List SourceDeclaration

def everyDeclarationIn :
    List SourceDeclaration → List SourceDeclaration → Bool
  | [], _ => true
  | declaration :: rest, candidates =>
      decide (declaration ∈ candidates) && everyDeclarationIn rest candidates

def certificateShapeValid
    (externalNames : List Name)
    (declarations : List SourceDeclaration)
    (certificate : ResolverOrderCertificate) : Bool :=
  decide externalNames.Nodup &&
  decide (certificate.declaredNodes = declarations.map fun declaration => declaration.name) &&
  decide certificate.declaredNodes.Nodup &&
  decide ((certificate.orderedDeclarations.map fun declaration => declaration.name).Nodup) &&
  everyDeclarationIn declarations certificate.orderedDeclarations &&
  everyDeclarationIn certificate.orderedDeclarations declarations &&
  decide (certificate.dependencyEdges = expectedDependencyEdges declarations)

def checkResolverOrderCertificate
    (externalNames : List Name)
    (declarations : List SourceDeclaration)
    (certificate : ResolverOrderCertificate) : Bool :=
  certificateShapeValid externalNames declarations certificate &&
    checkOrderedFrom externalNames certificate.orderedDeclarations

theorem accepted_certificate_has_valid_shape
    {externalNames : List Name} {declarations : List SourceDeclaration}
    {certificate : ResolverOrderCertificate}
    (accepted :
      checkResolverOrderCertificate externalNames declarations certificate = true) :
    certificateShapeValid externalNames declarations certificate = true := by
  cases shape : certificateShapeValid externalNames declarations certificate with
  | false =>
      simp [checkResolverOrderCertificate, shape] at accepted
  | true =>
      rfl

theorem accepted_certificate_implies_ordered
    {externalNames : List Name} {declarations : List SourceDeclaration}
    {certificate : ResolverOrderCertificate}
    {externalContext : SourceContext}
    (accepted :
      checkResolverOrderCertificate externalNames declarations certificate = true)
    (externalDomain : ContextDomain externalContext externalNames)
    (typed : ∀ declaration, declaration ∈ certificate.orderedDeclarations →
      SourceHasType
        (extendSourceDeclarations externalContext certificate.orderedDeclarations)
        declaration.value declaration.type) :
    SourceDeclarationsOrdered externalContext
      (extendSourceDeclarations externalContext certificate.orderedDeclarations)
      certificate.orderedDeclarations := by
  cases shape : certificateShapeValid externalNames declarations certificate with
  | false =>
      simp [checkResolverOrderCertificate, shape] at accepted
  | true =>
      exact checkOrderedFrom_sound externalDomain
        (by simpa [checkResolverOrderCertificate, shape] using accepted)
        typed

theorem accepted_certificate_preserves_typing
    {externalNames : List Name} {declarations : List SourceDeclaration}
    {certificate : ResolverOrderCertificate}
    {externalContext : SourceContext} {core : CoreContext}
    (accepted :
      checkResolverOrderCertificate externalNames declarations certificate = true)
    (externalDomain : ContextDomain externalContext externalNames)
    (typed : ∀ declaration, declaration ∈ certificate.orderedDeclarations →
      SourceHasType
        (extendSourceDeclarations externalContext certificate.orderedDeclarations)
        declaration.value declaration.type)
    {body : SourceExpr} {resultType : SourceType}
    (bodyTyped :
      SourceHasType
        (extendSourceDeclarations externalContext certificate.orderedDeclarations)
        body resultType)
    (agreement : ContextAgreement externalContext core) :
    CoreHasType core
      (lower (lowerDeclarations certificate.orderedDeclarations body))
      (lowerType resultType) :=
  SourcePreservation.lower_ordered_declarations_preserves_typing
    (accepted_certificate_implies_ordered accepted externalDomain typed)
    bodyTyped agreement

def exampleBase : SourceDeclaration :=
  { name := 1, type := .rat, value := .rational 10 }

def exampleAnswer : SourceDeclaration :=
  { name := 2, type := .rat, value := .add (.variable 1) (.rational 2) }

def exampleDeclarations : List SourceDeclaration :=
  [exampleAnswer, exampleBase]

def exampleCertificate : ResolverOrderCertificate :=
  { declaredNodes := [2, 1]
    dependencyEdges := [(1, 2)]
    orderedDeclarations := [exampleBase, exampleAnswer] }

example : checkResolverOrderCertificate [] exampleDeclarations exampleCertificate = true := by
  decide

def reversedCertificate : ResolverOrderCertificate :=
  { exampleCertificate with orderedDeclarations := [exampleAnswer, exampleBase] }

example : checkResolverOrderCertificate [] exampleDeclarations reversedCertificate = false := by
  decide

def missingEdgeCertificate : ResolverOrderCertificate :=
  { exampleCertificate with dependencyEdges := [] }

example : checkResolverOrderCertificate [] exampleDeclarations missingEdgeCertificate = false := by
  decide

def duplicateNodeCertificate : ResolverOrderCertificate :=
  { exampleCertificate with declaredNodes := [2, 2] }

example : checkResolverOrderCertificate [] exampleDeclarations duplicateNodeCertificate = false := by
  decide

def cycleLeft : SourceDeclaration :=
  { name := 3, type := .rat, value := .variable 4 }

def cycleRight : SourceDeclaration :=
  { name := 4, type := .rat, value := .variable 3 }

def cycleDeclarations : List SourceDeclaration := [cycleLeft, cycleRight]

def cycleCertificate : ResolverOrderCertificate :=
  { declaredNodes := [3, 4]
    dependencyEdges := [(4, 3), (3, 4)]
    orderedDeclarations := [cycleLeft, cycleRight] }

example : checkResolverOrderCertificate [] cycleDeclarations cycleCertificate = false := by
  decide

def externalContext : SourceContext :=
  fun name => if name = 9 then some .rat else none

def externalDeclaration : SourceDeclaration :=
  { name := 10, type := .rat, value := .variable 9 }

def externalCertificate : ResolverOrderCertificate :=
  { declaredNodes := [10]
    dependencyEdges := []
    orderedDeclarations := [externalDeclaration] }

example : ContextDomain externalContext [9] := by
  intro name
  simp [ContextDomain, externalContext]

example : checkResolverOrderCertificate [9] [externalDeclaration] externalCertificate = true := by
  decide

example : checkResolverOrderCertificate [] [externalDeclaration] externalCertificate = false := by
  decide

example :
    sourceFreeNames (.lambda 7 .rat (.add (.variable 7) (.variable 8))) = [8] := by
  decide

example :
    sourceFreeNames (.letIn 7 .rat (.variable 8) (.variable 7)) = [8] := by
  decide

end ResolverCertificate
end Arithion
