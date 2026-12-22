import Lean
import Arithion.ResolverCertificateJson

open Lean
open Arithion.ResolverCertificateJson

private def ioOfExcept {α : Type} (result : Except String α) : IO α :=
  match result with
  | .ok value => pure value
  | .error error => throw <| IO.userError error

private def jsonField (value : Json) (key : String) : IO Json :=
  ioOfExcept (value.getObjVal? key)

private def jsonArray (value : Json) : IO (Array Json) :=
  ioOfExcept value.getArr?

private def jsonString (value : Json) : IO String :=
  ioOfExcept value.getStr?

private def arrayAt (values : Array Json) (index : Nat) : IO Json := do
  let some value := values[index]? |
    throw <| IO.userError s!"JSON array index {index} is missing"
  pure value

private def replaceArrayItem (values : Array Json) (index : Nat) (value : Json) :
    Array Json :=
  (values.toList.take index ++ [value] ++ values.toList.drop (index + 1)).toArray

private def findModuleRecord (document : Json) (moduleName : String) : IO Json := do
  let modules ← jsonArray (← jsonField document "modules")
  for module in modules do
    let name ← jsonString (← jsonField module "module")
    if name == moduleName then
      return module
  throw <| IO.userError s!"module record not found: {moduleName}"

private def replaceModuleRecord
    (document : Json) (moduleName : String) (replacement : Json) : IO Json := do
  let modules ← jsonArray (← jsonField document "modules")
  let mut updated := #[]
  let mut found := false
  for module in modules do
    let name ← jsonString (← jsonField module "module")
    if name == moduleName then
      updated := updated.push replacement
      found := true
    else
      updated := updated.push module
  if !found then
    throw <| IO.userError s!"module record not found: {moduleName}"
  pure <| document.setObjVal! "modules" (Json.arr updated)

private def setModuleField
    (document : Json) (moduleName key : String) (value : Json) : IO Json := do
  let module ← findModuleRecord document moduleName
  let replacement := module.setObjVal! key value
  replaceModuleRecord document moduleName replacement

private def setModuleCertificateField
    (document : Json) (moduleName key : String) (value : Json) : IO Json := do
  let module ← findModuleRecord document moduleName
  let certificate ← jsonField module "certificate"
  let replacementCertificate := certificate.setObjVal! key value
  let replacementModule := module.setObjVal! "certificate" replacementCertificate
  replaceModuleRecord document moduleName replacementModule

private def findDeclarationRecord
    (module : Json) (declarationName : String) : IO (Nat × Json) := do
  let declarations ← jsonArray (← jsonField module "declarations")
  let mut index := 0
  for declaration in declarations do
    let name ← jsonString (← jsonField declaration "declaration")
    if name == declarationName then
      return (index, declaration)
    index := index + 1
  throw <| IO.userError s!"declaration not found: {declarationName}"

private def replaceDeclarationRecord
    (document : Json) (moduleName : String) (index : Nat) (replacement : Json) :
    IO Json := do
  let module ← findModuleRecord document moduleName
  let declarations ← jsonArray (← jsonField module "declarations")
  let updated := Json.arr (replaceArrayItem declarations index replacement)
  let updatedModule := module.setObjVal! "declarations" updated
  replaceModuleRecord document moduleName updatedModule

private def findBinderId
    (document : Json) (moduleName declarationName : String) (path : List String) :
    IO Nat := do
  let entries ← jsonArray (← jsonField document "name_table")
  for entry in entries do
    let kind ← jsonString (← jsonField entry "kind")
    let module ← jsonString (← jsonField entry "module")
    let declaration ← jsonString (← jsonField entry "declaration")
    if kind == "binder" && module == moduleName && declaration == declarationName then
      let entryPathJson ← jsonArray (← jsonField entry "path")
      let entryPath ← entryPathJson.mapM jsonString
      if entryPath.toList == path then
        return ← ioOfExcept ((← jsonField entry "id").getNat?)
  throw <| IO.userError s!"binder path not found: {moduleName}.{declarationName}"

private def setFirstDeclarationField
    (document : Json) (key : String) (value : Json) : IO Json := do
  let modules ← jsonArray (← jsonField document "modules")
  let module ← arrayAt modules 0
  let moduleName ← jsonString (← jsonField module "module")
  let declarations ← jsonArray (← jsonField module "declarations")
  let declaration ← arrayAt declarations 0
  let replacementDeclaration := declaration.setObjVal! key value
  let replacementDeclarations :=
    Json.arr (replaceArrayItem declarations 0 replacementDeclaration)
  let replacementModule := module.setObjVal! "declarations" replacementDeclarations
  replaceModuleRecord document moduleName replacementModule



private def findGlobalId (document : Json) (moduleName declarationName : String) : IO Nat := do
  let entries ← jsonArray (← jsonField document "name_table")
  for entry in entries do
    let kind ← jsonString (← jsonField entry "kind")
    let module ← jsonString (← jsonField entry "module")
    let declaration ← jsonString (← jsonField entry "declaration")
    if kind == "global" && module == moduleName && declaration == declarationName then
      return ← ioOfExcept ((← jsonField entry "id").getNat?)
  throw <| IO.userError s!"global declaration not found: {moduleName}.{declarationName}"

private def updateFirstVariableField (record : Json) (key : String) (value : Json) : IO Json := do
  let expression ← jsonField record "value"
  let left ← jsonField expression "left"
  let updatedLeft := left.setObjVal! key value
  let updatedExpression := expression.setObjVal! "left" updatedLeft
  pure (record.setObjVal! "value" updatedExpression)

private def setFirstVariableField (document : Json) (key : String) (value : Json) : IO Json := do
  let module ← arrayAt (← jsonArray (← jsonField document "modules")) 0
  let moduleName ← jsonString (← jsonField module "module")
  let declarations ← jsonArray (← jsonField module "declarations")
  let declaration ← arrayAt declarations 0
  let declarationName ← jsonString (← jsonField declaration "declaration")
  let updatedDeclaration ← updateFirstVariableField declaration key value
  let updatedDocument ← replaceDeclarationRecord document moduleName 0 updatedDeclaration
  let updatedModule ← findModuleRecord updatedDocument moduleName
  let certificate ← jsonField updatedModule "certificate"
  let ordered ← jsonArray (← jsonField certificate "ordered_declarations")
  let mut updatedOrdered := #[]
  let mut found := false
  for orderedDeclaration in ordered do
    let name ← jsonString (← jsonField orderedDeclaration "declaration")
    if name == declarationName then
      updatedOrdered := updatedOrdered.push updatedDeclaration
      found := true
    else
      updatedOrdered := updatedOrdered.push orderedDeclaration
  if !found then
    throw <| IO.userError "ordered declaration copy was not found"
  let updatedCertificate := certificate.setObjVal! "ordered_declarations" (Json.arr updatedOrdered)
  let updatedModuleRecord := updatedModule.setObjVal! "certificate" updatedCertificate
  replaceModuleRecord updatedDocument moduleName updatedModuleRecord

private def setFirstVariableName (document : Json) (newName : Nat) : IO Json :=
  setFirstVariableField document "name" (Json.num newName)

private def setFirstVariableSpelling (document : Json) (spelling : String) : IO Json :=
  setFirstVariableField document "spelling" (Json.str spelling)

private def setBinderSpelling
    (document : Json) (moduleName declarationName : String)
    (path : List String) (newSpelling : String) : IO Json := do
  let entries ← jsonArray (← jsonField document "name_table")
  let mut updated := #[]
  let mut found := false
  for entry in entries do
    let kind ← jsonString (← jsonField entry "kind")
    let module ← jsonString (← jsonField entry "module")
    let declaration ← jsonString (← jsonField entry "declaration")
    if kind == "binder" && module == moduleName && declaration == declarationName then
      let entryPath ← (← jsonArray (← jsonField entry "path")).mapM jsonString
      if entryPath.toList == path then
        updated := updated.push (entry.setObjVal! "spelling" (Json.str newSpelling))
        found := true
      else
        updated := updated.push entry
    else
      updated := updated.push entry
  if !found then
    throw <| IO.userError "binder spelling target was not found"
  pure <| document.setObjVal! "name_table" (Json.arr updated)

private def setHigherVariableName
    (document : Json) (side : String) (newName : Nat) : IO Json := do
  let bridge ← findModuleRecord document "bridge.math"
  let (index, higher) ← findDeclarationRecord bridge "higher"
  let value ← jsonField higher "value"
  let outerBody ← jsonField value "body"
  let innerBody ← jsonField outerBody "body"
  let selectedValue ← jsonField innerBody side
  let updatedVariable := selectedValue.setObjVal! "name" (Json.num newName)
  let updatedInnerBody := innerBody.setObjVal! side updatedVariable
  let updatedOuterBody := outerBody.setObjVal! "body" updatedInnerBody
  let updatedValue := value.setObjVal! "body" updatedOuterBody
  let updatedHigher := higher.setObjVal! "value" updatedValue
  let updatedDocument ← replaceDeclarationRecord document "bridge.math" index updatedHigher
  let updatedBridge ← findModuleRecord updatedDocument "bridge.math"
  let certificate ← jsonField updatedBridge "certificate"
  let ordered ← jsonArray (← jsonField certificate "ordered_declarations")
  let mut updatedOrdered := #[]
  let mut found := false
  for declaration in ordered do
    let name ← jsonString (← jsonField declaration "declaration")
    if name == "higher" then
      updatedOrdered := updatedOrdered.push updatedHigher
      found := true
    else
      updatedOrdered := updatedOrdered.push declaration
  if !found then
    throw <| IO.userError "ordered higher declaration copy was not found"
  let updatedCertificate := certificate.setObjVal! "ordered_declarations" (Json.arr updatedOrdered)
  let updatedModule := updatedBridge.setObjVal! "certificate" updatedCertificate
  replaceModuleRecord updatedDocument "bridge.math" updatedModule


private def setClosureRightVariableName (document : Json) (newName : Nat) : IO Json := do
  let bridge ← findModuleRecord document "bridge.math"
  let (index, closure) ← findDeclarationRecord bridge "closure"
  let value ← jsonField closure "value"
  let body ← jsonField value "body"
  let rightNode ← jsonField body "right"
  let updatedRight := rightNode.setObjVal! "name" (Json.num newName)
  let updatedBody := body.setObjVal! "right" updatedRight
  let updatedValue := value.setObjVal! "body" updatedBody
  let updatedClosure := closure.setObjVal! "value" updatedValue
  let updatedDocument ← replaceDeclarationRecord document "bridge.math" index updatedClosure
  let updatedBridge ← findModuleRecord updatedDocument "bridge.math"
  let certificate ← jsonField updatedBridge "certificate"
  let ordered ← jsonArray (← jsonField certificate "ordered_declarations")
  let mut updatedOrdered := #[]
  let mut found := false
  for declaration in ordered do
    let name ← jsonString (← jsonField declaration "declaration")
    if name == "closure" then
      updatedOrdered := updatedOrdered.push updatedClosure
      found := true
    else
      updatedOrdered := updatedOrdered.push declaration
  if !found then
    throw <| IO.userError "ordered closure declaration copy was not found"
  let updatedCertificate := certificate.setObjVal! "ordered_declarations" (Json.arr updatedOrdered)
  let updatedModule := updatedBridge.setObjVal! "certificate" updatedCertificate
  replaceModuleRecord updatedDocument "bridge.math" updatedModule

private def setHigherLeftVariableName (document : Json) (newName : Nat) : IO Json :=
  setHigherVariableName document "left" newName

private def setHigherRightVariableName (document : Json) (newName : Nat) : IO Json :=
  setHigherVariableName document "right" newName



private def checkFixture (path : String) : IO DecodedDocument := do
  let raw ← IO.FS.readFile path
  match decodeResolverOrderDocumentWithEvidence raw with
  | .error error => throw <| IO.userError s!"{path}: {error}"
  | .ok ⟨document, evidence⟩ =>
      if document.modules.isEmpty then
        throw <| IO.userError s!"{path}: certificate has no modules"
      if evidence.occurrences.isEmpty then
        throw <| IO.userError s!"{path}: certificate has no checked variable occurrences"
      let _typedDocument ← ioOfExcept
        (decodeTypedResolverOrderDocumentWithEvidence raw)
      IO.println s!"decoded and type-checked {document.modules.length} module certificate(s), retained {evidence.occurrences.length} resolved variable occurrence(s), and proved exact path/ID correspondence: {path}"
      pure document

private def ensureRejected (label raw : String) : IO Unit := do
  match decodeResolverOrderDocument raw with
  | .error _ => pure ()
  | .ok _ => throw <| IO.userError s!"malformed certificate was accepted: {label}"


/-- Change the first declaration type in both canonical record copies. -/
private def setFirstDeclarationTypeAndOrderedCopy
    (document : Json) (replacementType : Json) : IO Json := do
  let modules ← jsonArray (← jsonField document "modules")
  let module ← arrayAt modules 0
  let moduleName ← jsonString (← jsonField module "module")
  let declarations ← jsonArray (← jsonField module "declarations")
  let declaration ← arrayAt declarations 0
  let declarationId ← ioOfExcept ((← jsonField declaration "name").getNat?)
  let updatedDeclaration := declaration.setObjVal! "type" replacementType
  let updatedDeclarations :=
    Json.arr (replaceArrayItem declarations 0 updatedDeclaration)
  let certificate ← jsonField module "certificate"
  let ordered ← jsonArray (← jsonField certificate "ordered_declarations")
  let mut updatedOrdered := #[]
  let mut found := false
  for orderedDeclaration in ordered do
    let orderedId ← ioOfExcept ((← jsonField orderedDeclaration "name").getNat?)
    if orderedId == declarationId then
      updatedOrdered := updatedOrdered.push
        (orderedDeclaration.setObjVal! "type" replacementType)
      found := true
    else
      updatedOrdered := updatedOrdered.push orderedDeclaration
  if !found then
    throw <| IO.userError "ordered copy of the first declaration was not found"
  let updatedCertificate :=
    certificate.setObjVal! "ordered_declarations" (Json.arr updatedOrdered)
  let updatedModule :=
    (module.setObjVal! "declarations" updatedDeclarations).setObjVal!
      "certificate" updatedCertificate
  replaceModuleRecord document moduleName updatedModule

private def checkSingleModuleNegativeCases (raw : String) : IO Unit := do
  let parsed ← ioOfExcept (Json.parse raw)
  let modules ← jsonArray (← jsonField parsed "modules")
  let firstModule ← arrayAt modules 0
  let moduleName ← jsonString (← jsonField firstModule "module")
  let certificate ← jsonField firstModule "certificate"
  let declarationsJson ← jsonField firstModule "declarations"
  let declarations ← jsonArray declarationsJson

  let wrongVersion := parsed.setObjVal! "version" (Json.num 1)
  ensureRejected "unsupported version" wrongVersion.compress
  ensureRejected "noncanonical whitespace" (raw ++ " ")

  let wrongEdges := certificate.setObjVal! "dependency_edges" (Json.arr #[])
  let wrongEdgesModule := firstModule.setObjVal! "certificate" wrongEdges
  let wrongEdgesDocument ← replaceModuleRecord parsed moduleName wrongEdgesModule
  ensureRejected "missing dependency edge" wrongEdgesDocument.compress

  let wrongOrder := certificate.setObjVal! "ordered_declarations" declarationsJson
  let wrongOrderModule := firstModule.setObjVal! "certificate" wrongOrder
  let wrongOrderDocument ← replaceModuleRecord parsed moduleName wrongOrderModule
  ensureRejected "dependency order violation" wrongOrderDocument.compress

  let firstDeclaration ← arrayAt declarations 0
  let firstType ← jsonField firstDeclaration "type"
  let unknownType := firstType.setObjVal! "tag" (Json.str "unknownType")
  let unknownTypeDocument ← setFirstDeclarationField parsed "type" unknownType
  ensureRejected "unknown type tag" unknownTypeDocument.compress

  let firstValue ← jsonField firstDeclaration "value"
  let unknownExpression := firstValue.setObjVal! "tag" (Json.str "unknownExpression")
  let unknownExpressionDocument ← setFirstDeclarationField parsed "value" unknownExpression
  ensureRejected "unknown expression tag" unknownExpressionDocument.compress

  let rightValue ← jsonField firstValue "right"
  let unreducedRight := rightValue.setObjVal! "numerator" (Json.str "02")
  let unreducedExpression := firstValue.setObjVal! "right" unreducedRight
  let unreducedRationalDocument ← setFirstDeclarationField parsed "value" unreducedExpression
  ensureRejected "noncanonical rational numerator" unreducedRationalDocument.compress

  let unreducedRight :=
    (rightValue.setObjVal! "numerator" (Json.str "4")).setObjVal!
      "denominator" (Json.str "2")
  let unreducedExpression := firstValue.setObjVal! "right" unreducedRight
  let unreducedFractionDocument ← setFirstDeclarationField parsed "value" unreducedExpression
  ensureRejected "unreduced rational value" unreducedFractionDocument.compress

  let nameTable ← jsonArray (← jsonField parsed "name_table")
  let firstName ← arrayAt nameTable 0
  let secondName ← arrayAt nameTable 1
  let secondId ← jsonField secondName "id"
  let duplicateFirstName := firstName.setObjVal! "id" secondId
  let duplicateNameTable := Json.arr (replaceArrayItem nameTable 0 duplicateFirstName)
  let duplicateIdDocument := parsed.setObjVal! "name_table" duplicateNameTable
  ensureRejected "duplicate name identifier" duplicateIdDocument.compress

  let missingNodes := certificate.setObjVal! "declared_nodes" (Json.arr #[])
  let missingNodesModule := firstModule.setObjVal! "certificate" missingNodes
  let missingNodesDocument ← replaceModuleRecord parsed moduleName missingNodesModule
  ensureRejected "missing declared node" missingNodesDocument.compress

  let renamedDocument ← setFirstDeclarationField parsed "declaration"
    (Json.str "renamedDeclaration")
  ensureRejected "declaration/name-table mismatch" renamedDocument.compress

  let danglingReferenceDocument ← setFirstVariableName parsed 999
  ensureRejected "unavailable global identifier reference" danglingReferenceDocument.compress

  let wrongSpellingDocument ← setFirstVariableSpelling parsed "answer"
  ensureRejected "variable spelling does not match its identifier" wrongSpellingDocument.compress

  let nameTable ← jsonArray (← jsonField parsed "name_table")
  let firstName ← arrayAt nameTable 0
  let firstGlobalId ← ioOfExcept ((← jsonField firstName "id").getNat?)
  let redirectedReferenceDocument ← setFirstVariableName parsed firstGlobalId
  ensureRejected "valid but mismatched global identifier" redirectedReferenceDocument.compress

  let wrongDeclarationType ← setFirstDeclarationTypeAndOrderedCopy parsed
    (Json.mkObj [("tag", Json.str "bool")])
  match decodeResolverOrderDocument wrongDeclarationType.compress with
  | .error error =>
      throw <| IO.userError s!"resolver-only v2 API unexpectedly rejected the type-only mutation: {error}"
  | .ok _ => pure ()
  match decodeTypedResolverOrderDocumentWithEvidence wrongDeclarationType.compress with
  | .error _ => pure ()
  | .ok _ =>
      throw <| IO.userError "typed decoder accepted a declaration whose initializer has a different type"
  IO.println "Typed Lean decoder rejected the type mismatch; resolver-only decoder remained compatible"


  IO.println "Lean decoder rejected fourteen single-module malformed variants"

private def checkMultiModuleNegativeCases (raw : String) : IO Unit := do
  let parsed ← ioOfExcept (Json.parse raw)

  let nameTable ← jsonArray (← jsonField parsed "name_table")
  let mut updatedNameTable := #[]
  let mut changedBinder := false
  for entry in nameTable do
    let kind ← jsonString (← jsonField entry "kind")
    if kind == "binder" && !changedBinder then
      let wrongPath := entry.setObjVal! "path" (Json.arr #[Json.str "not_a_binder_path"])
      updatedNameTable := updatedNameTable.push wrongPath
      changedBinder := true
    else
      updatedNameTable := updatedNameTable.push entry
  if !changedBinder then
    throw <| IO.userError "multi-module fixture has no binder entry"
  let wrongBinderDocument := parsed.setObjVal! "name_table" (Json.arr updatedNameTable)
  ensureRejected "binder structural path mismatch" wrongBinderDocument.compress

  let wrongImportsDocument ←
    setModuleField parsed "bridge.math" "imports" (Json.arr #[])
  ensureRejected "missing direct import" wrongImportsDocument.compress

  let duplicateImportsDocument ←
    setModuleField parsed "bridge.math" "imports"
      (Json.arr #[Json.str "base.math", Json.str "base.math"])
  ensureRejected "duplicate direct import" duplicateImportsDocument.compress

  let moduleOrder ← jsonArray (← jsonField parsed "module_order")
  let reversedOrder := Json.arr (moduleOrder.toList.reverse.toArray)
  let wrongModuleOrder := parsed.setObjVal! "module_order" reversedOrder
  ensureRejected "noncanonical module order" wrongModuleOrder.compress

  let missingLocalEdges ←
    setModuleCertificateField parsed "bridge.math" "dependency_edges" (Json.arr #[])
  ensureRejected "missing local declaration edge" missingLocalEdges.compress

  let bridge ← findModuleRecord parsed "bridge.math"
  let bridgeCertificate ← jsonField bridge "certificate"
  let ordered ← jsonArray (← jsonField bridgeCertificate "ordered_declarations")
  let firstOrdered ← arrayAt ordered 0
  let renamedOrdered := firstOrdered.setObjVal! "declaration" (Json.str "wrongMetadata")
  let wrongOrderedArray := Json.arr (replaceArrayItem ordered 0 renamedOrdered)
  let wrongOrderedCertificate :=
    bridgeCertificate.setObjVal! "ordered_declarations" wrongOrderedArray
  let wrongOrderedModule := bridge.setObjVal! "certificate" wrongOrderedCertificate
  let wrongOrderedDocument ← replaceModuleRecord parsed "bridge.math" wrongOrderedModule
  ensureRejected "ordered declaration metadata mismatch" wrongOrderedDocument.compress

  let wrongBinderId ←
    findBinderId parsed "bridge.math" "closure" ["lambda_parameter"]
  let wrongBinderReferenceDocument ←
    setHigherRightVariableName parsed wrongBinderId
  ensureRejected "out-of-scope binder identifier reference" wrongBinderReferenceDocument.compress

  let wrongBinderSpellingDocument ← setBinderSpelling parsed
    "bridge.math" "closure" ["lambda_parameter"] "not_y"
  ensureRejected "binder spelling mismatch" wrongBinderSpellingDocument.compress

  let outerHigherId ← findBinderId parsed "bridge.math" "higher" ["lambda_parameter"]
  let wrongShadowingDocument ← setHigherLeftVariableName parsed outerHigherId
  ensureRejected "nearest repeated-name binder was bypassed" wrongShadowingDocument.compress

  let importedXId ← findGlobalId parsed "base.math" "x"
  let wrongImportedShadowDocument ← setHigherRightVariableName parsed importedXId
  ensureRejected "lexical binder did not shadow direct-import name" wrongImportedShadowDocument.compress

  let importedTwiceId ← findGlobalId parsed "base.math" "twice"
  let wrongImportedIdDocument ← setClosureRightVariableName parsed importedTwiceId
  ensureRejected "direct-import spelling resolves to the wrong imported ID" wrongImportedIdDocument.compress

  IO.println "Lean decoder rejected eleven multi-module malformed variants"


private def checkFixtureCollection (path : String) : IO Unit := do
  let raw ← IO.FS.readFile path
  let json ←
    match Json.parse raw with
    | .ok value => pure value
    | .error error => throw <| IO.userError s!"invalid namespace stress fixture JSON: {error}"
  let certificates ← jsonArray json
  if certificates.isEmpty then
    throw <| IO.userError "namespace stress fixture contains no certificates"
  for certificate in certificates do
    let canonical := certificate.compress
    match decodeResolverOrderDocumentWithEvidence canonical with
    | .error error =>
        throw <| IO.userError s!"generated namespace certificate was rejected: {error}"
    | .ok ⟨document, evidence⟩ =>
        if document.modules.isEmpty then
          throw <| IO.userError "generated namespace certificate has no reachable modules"
        if evidence.occurrences.isEmpty then
          throw <| IO.userError "generated namespace certificate has no variable occurrences"
        let _typedDocument ← ioOfExcept
          (decodeTypedResolverOrderDocumentWithEvidence canonical)
        pure ()
  IO.println s!"Lean decoded and type-checked {certificates.size} generated namespace graph certificates"

def main (args : List String) : IO Unit := do
  let some primaryPath := args.head? |
    throw <| IO.userError "expected a one-module resolver certificate fixture path"
  let some multiPath := (args.drop 1).head? |
    throw <| IO.userError "expected a multi-module resolver certificate fixture path"
  let some astPath := (args.drop 2).head? |
    throw <| IO.userError "expected an all-expression-nodes AST correspondence fixture path"
  let some namespaceStressPath := (args.drop 3).head? |
    throw <| IO.userError "expected generated namespace graph certificate fixtures"
  let primaryRaw ← IO.FS.readFile primaryPath
  let multiRaw ← IO.FS.readFile multiPath
  let _ ← checkFixture primaryPath
  let _ ← checkFixture multiPath
  let _ ← checkFixture astPath
  checkSingleModuleNegativeCases primaryRaw
  checkMultiModuleNegativeCases multiRaw
  checkFixtureCollection namespaceStressPath
