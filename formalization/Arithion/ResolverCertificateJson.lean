import Lean
import Arithion.ResolverCertificate

namespace Arithion
namespace ResolverCertificateJson

open Lean
open SourcePreservation
open ResolverCertificate

abbrev CertName := SourcePreservation.Name

private def maxInputBytes : Nat := 8 * 1024 * 1024
private def maxJsonDepth : Nat := 256
private def maxJsonNodes : Nat := 200000
private def maxModules : Nat := 128
private def maxDeclarations : Nat := 256
private def maxNameEntries : Nat := 100000
private def maxDecimalDigits : Nat := 4096

private structure ScanState where
  inString : Bool := false
  escaped : Bool := false
  depth : Nat := 0
  valid : Bool := true

private def scanJsonChar (state : ScanState) (c : Char) : ScanState :=
  if !state.valid then state
  else if state.inString then
    if state.escaped then { state with escaped := false }
    else if c == '\\' then { state with escaped := true }
    else if c == '"' then { state with inString := false }
    else state
  else if c == '"' then { state with inString := true }
  else if c == '{' || c == '[' then
    if state.depth >= maxJsonDepth then { state with valid := false }
    else { state with depth := state.depth + 1 }
  else if c == '}' || c == ']' then
    if state.depth == 0 then { state with valid := false }
    else { state with depth := state.depth - 1 }
  else state

private partial def jsonNodeCount : Json → Nat
  | .null => 1
  | .bool _ => 1
  | .num _ => 1
  | .str _ => 1
  | .arr items => items.foldl (fun count item => count + jsonNodeCount item) 1
  | .obj fields => fields.foldl (fun count _ item => count + jsonNodeCount item) 1

private def parseCanonicalJson (raw : String) : Except String Json := do
  if raw.utf8ByteSize > maxInputBytes then
    throw s!"certificate exceeds {maxInputBytes} UTF-8 bytes"
  if !(raw.toList.all fun c => c.toNat < 128) then
    throw "certificate transport must be ASCII JSON"
  let scan := raw.foldl scanJsonChar {}
  if !scan.valid || scan.inString || scan.escaped || scan.depth != 0 then
    throw "certificate JSON nesting or string delimiters are invalid"
  let json ← Json.parse raw
  if json.compress != raw then
    throw "certificate JSON is not canonical compact JSON or contains duplicate keys"
  if jsonNodeCount json > maxJsonNodes then
    throw s!"certificate JSON exceeds the {maxJsonNodes}-node limit"
  pure json

private def exactObjectKeys (json : Json) (keys : List String) : Except String Unit := do
  let fields ← json.getObj?
  if fields.size != keys.length then
    throw "JSON object has missing or unexpected fields"
  for key in keys do
    match fields.get? key with
    | none => throw s!"missing JSON field: {key}"
    | some _ => pure ()

private def field (json : Json) (key : String) : Except String Json :=
  json.getObjVal? key

private def stringField (json : Json) (key : String) : Except String String := do
  (← field json key).getStr?

private def natField (json : Json) (key : String) : Except String Nat := do
  let value ← (← field json key).getNat?
  if value >= maxNameEntries then
    throw s!"numeric identifier exceeds the {maxNameEntries} limit"
  pure value

private def decodeArray {α : Type} (decode : Json → Except String α)
    (json : Json) : Except String (List α) := do
  let items ← json.getArr?
  items.toList.mapM decode

private def decodeStringList (json : Json) : Except String (List String) :=
  decodeArray Json.getStr? json

private def decodeNatList (json : Json) : Except String (List Nat) := do
  let values ← decodeArray Json.getNat? json
  if !(values.all fun value => value < maxNameEntries) then
    throw s!"numeric identifier list exceeds the {maxNameEntries} limit"
  pure values

private def parseCanonicalNatString (text : String) : Except String Nat := do
  let digits := text.toList
  if digits.isEmpty || digits.length > maxDecimalDigits then
    throw "rational integer has an invalid digit count"
  if !(digits.all fun c => '0' <= c && c <= '9') then
    throw "rational integer is not an unsigned decimal string"
  if digits.length > 1 && digits.head? == some '0' then
    throw "rational integer has leading zeroes"
  pure <| digits.foldl (fun value digit =>
    value * 10 + (digit.toNat - '0'.toNat)) 0

private def parseCanonicalIntString (text : String) : Except String Int := do
  if text.startsWith "-" then
    let magnitude ← parseCanonicalNatString (text.drop 1).toString
    if magnitude == 0 then
      throw "negative zero is not a canonical rational numerator"
    pure (-(Int.ofNat magnitude))
  else
    Int.ofNat <$> parseCanonicalNatString text

private def decodeRat (json : Json) : Except String Rat := do
  exactObjectKeys json ["tag", "numerator", "denominator"]
  let tag ← stringField json "tag"
  if tag != "rational" then throw "rational expression has an incorrect tag"
  let numerator ← parseCanonicalIntString (← stringField json "numerator")
  let denominator ← parseCanonicalNatString (← stringField json "denominator")
  if denZero : denominator = 0 then
    throw "rational denominator must be positive"
  else
    let value := Rat.normalize numerator denominator denZero
    if value.num != numerator || value.den != denominator then
      throw "rational components are not in reduced canonical form"
    pure value

def decodeSourceType : Nat → Json → Except String SourceType
  | 0, _ => throw "source type nesting exceeds its limit"
  | fuel + 1, json => do
      let tag ← stringField json "tag"
      match tag with
      | "rat" =>
          exactObjectKeys json ["tag"]
          pure .rat
      | "gaussianRat" =>
          exactObjectKeys json ["tag"]
          pure .gaussianRat
      | "bool" =>
          exactObjectKeys json ["tag"]
          pure .bool
      | "function" =>
          exactObjectKeys json ["tag", "domain", "codomain"]
          let domain ← decodeSourceType fuel (← field json "domain")
          let codomain ← decodeSourceType fuel (← field json "codomain")
          pure (.function domain codomain)
      | _ => throw s!"unknown source type tag: {tag}"

def decodeSourceExpr : Nat → Json → Except String SourceExpr
  | 0, _ => throw "source expression nesting exceeds its limit"
  | fuel + 1, json => do
      let tag ← stringField json "tag"
      match tag with
      | "rational" => .rational <$> decodeRat json
      | "boolean" =>
          exactObjectKeys json ["tag", "value"]
          pure (.boolean (← (← field json "value").getBool?))
      | "variable" =>
          exactObjectKeys json ["tag", "name", "spelling"]
          let _spelling ← stringField json "spelling"
          pure (.variable (← natField json "name"))
      | "add" =>
          exactObjectKeys json ["tag", "left", "right"]
          let left ← decodeSourceExpr fuel (← field json "left")
          let right ← decodeSourceExpr fuel (← field json "right")
          pure (.add left right)
      | "multiply" =>
          exactObjectKeys json ["tag", "left", "right"]
          let left ← decodeSourceExpr fuel (← field json "left")
          let right ← decodeSourceExpr fuel (← field json "right")
          pure (.multiply left right)
      | "equal" =>
          exactObjectKeys json ["tag", "left", "right"]
          let left ← decodeSourceExpr fuel (← field json "left")
          let right ← decodeSourceExpr fuel (← field json "right")
          pure (.equal left right)
      | "apply" =>
          exactObjectKeys json ["tag", "function", "argument"]
          let fn ← decodeSourceExpr fuel (← field json "function")
          let arg ← decodeSourceExpr fuel (← field json "argument")
          pure (.apply fn arg)
      | "lambda" =>
          exactObjectKeys json ["tag", "parameter", "domain", "body"]
          let parameter ← natField json "parameter"
          let domain ← decodeSourceType 32 (← field json "domain")
          let body ← decodeSourceExpr fuel (← field json "body")
          pure (.lambda parameter domain body)
      | "letIn" =>
          exactObjectKeys json ["tag", "name", "type", "value", "body"]
          let name ← natField json "name"
          let type ← decodeSourceType 32 (← field json "type")
          let value ← decodeSourceExpr fuel (← field json "value")
          let body ← decodeSourceExpr fuel (← field json "body")
          pure (.letIn name type value body)
      | _ => throw s!"unknown source expression tag: {tag}"

structure DecodedDeclaration where
  source : SourceDeclaration
  declarationName : String
  kind : String
  valueJson : Json

private def decodeDeclaration (json : Json) : Except String DecodedDeclaration := do
  exactObjectKeys json ["name", "declaration", "kind", "type", "value"]
  let name ← natField json "name"
  let declarationName ← stringField json "declaration"
  let kind ← stringField json "kind"
  if kind != "value" && kind != "function" then
    throw s!"unknown source declaration kind: {kind}"
  let type ← decodeSourceType 32 (← field json "type")
  let valueJson ← field json "value"
  let value ← decodeSourceExpr 128 valueJson
  pure ⟨⟨name, type, value⟩, declarationName, kind, valueJson⟩

private def decodeSourceDeclaration (json : Json) : Except String SourceDeclaration :=
  (decodeDeclaration json).map fun declaration => declaration.source

private def declarationKindValid (declaration : DecodedDeclaration) : Bool :=
  match declaration.kind, declaration.source.value, declaration.source.type with
  | "value", _, _ => true
  | "function", .lambda _ parameterType _, .function declaredDomain _ =>
      decide (parameterType = declaredDomain)
  | _, _, _ => false

structure DecodedNameEntry where
  id : CertName
  kind : String
  moduleName : String
  declarationName : String
  spelling : String
  binderPath : List String
  deriving Repr

private def decodeNameEntry (json : Json) : Except String DecodedNameEntry := do
  let kind ← stringField json "kind"
  let id ← natField json "id"
  let moduleName ← stringField json "module"
  let declarationName ← stringField json "declaration"
  match kind with
  | "global" =>
      exactObjectKeys json ["id", "kind", "module", "declaration"]
      pure ⟨id, kind, moduleName, declarationName, declarationName, []⟩
  | "binder" =>
      exactObjectKeys json ["id", "kind", "module", "declaration", "path", "spelling"]
      let path ← decodeStringList (← field json "path")
      let spelling ← stringField json "spelling"
      if path.isEmpty then throw "binder path must not be empty"
      pure ⟨id, kind, moduleName, declarationName, spelling, path⟩
  | _ => throw s!"unknown name-table kind: {kind}"

private def decodeEdge (json : Json) : Except String (CertName × CertName) := do
  let values ← json.getArr?
  match values.toList with
  | [dependency, dependent] => do
      let dependencyId ← dependency.getNat?
      let dependentId ← dependent.getNat?
      if dependencyId >= maxNameEntries || dependentId >= maxNameEntries then
        throw "dependency edge identifier exceeds the limit"
      return (dependencyId, dependentId)
  | _ => throw "dependency edge must contain exactly two IDs"

private def decodeResolverCertificate (json : Json) :
    Except String ResolverOrderCertificate := do
  exactObjectKeys json ["declared_nodes", "dependency_edges", "ordered_declarations"]
  let declaredNodes ← decodeNatList (← field json "declared_nodes")
  let dependencyEdges ← decodeArray decodeEdge (← field json "dependency_edges")
  let orderedDeclarations ← decodeArray decodeSourceDeclaration (← field json "ordered_declarations")
  pure ⟨declaredNodes, dependencyEdges, orderedDeclarations⟩

structure DecodedModule where
  moduleName : String
  imports : List String
  externalNames : List CertName
  declarations : List DecodedDeclaration
  orderedDeclarations : List DecodedDeclaration
  certificate : ResolverOrderCertificate

private def decodeModule (json : Json) : Except String DecodedModule := do
  exactObjectKeys json ["module", "imports", "external_names", "declarations", "certificate"]
  let moduleName ← stringField json "module"
  let imports ← decodeStringList (← field json "imports")
  let externalNames ← decodeNatList (← field json "external_names")
  let declarations ← decodeArray decodeDeclaration (← field json "declarations")
  let certificateJson ← field json "certificate"
  let certificate ← decodeResolverCertificate certificateJson
  let orderedDeclarations ← decodeArray decodeDeclaration (← field certificateJson "ordered_declarations")
  pure ⟨moduleName, imports, externalNames, declarations, orderedDeclarations, certificate⟩

structure DecodedDocument where
  rootModule : String
  moduleOrder : List String
  nameTable : List DecodedNameEntry
  modules : List DecodedModule

private def decodeDocument (json : Json) : Except String DecodedDocument := do
  exactObjectKeys json ["version", "name_encoding", "root_module", "module_order", "name_table", "modules"]
  if (← natField json "version") != 2 then
    throw "unsupported resolver-order certificate version"
  if (← stringField json "name_encoding") !=
      "sorted-global-declarations-then-lexical-binder-paths-with-source-spellings-v2" then
    throw "unsupported name encoding"
  let rootModule ← stringField json "root_module"
  let moduleOrder ← decodeStringList (← field json "module_order")
  let nameTable ← decodeArray decodeNameEntry (← field json "name_table")
  let modules ← decodeArray decodeModule (← field json "modules")
  pure ⟨rootModule, moduleOrder, nameTable, modules⟩

private def findStringIndex (values : List String) (target : String) : Option Nat :=
  match values with
  | [] => none
  | head :: tail =>
      if head == target then some 0
      else (findStringIndex tail target).map Nat.succ

private def moduleByName (modules : List DecodedModule) (name : String) :
    Option DecodedModule :=
  modules.find? (fun item => item.moduleName == name)

private def strictlySortedStrings : List String → Bool
  | [] => true
  | [_] => true
  | left :: right :: rest =>
      decide (left < right) && strictlySortedStrings (right :: rest)

private def insertGlobalByDeclarationName (entry : DecodedNameEntry) :
    List DecodedNameEntry → List DecodedNameEntry
  | [] => [entry]
  | head :: tail =>
      if entry.declarationName < head.declarationName then
        entry :: head :: tail
      else
        head :: insertGlobalByDeclarationName entry tail

private def sortGlobalEntries (entries : List DecodedNameEntry) : List DecodedNameEntry :=
  entries.foldl (fun sorted entry => insertGlobalByDeclarationName entry sorted) []

private def expectedExternalIds (entries : List DecodedNameEntry) (imports : List String) :
    List CertName :=
  imports.flatMap fun imported =>
    (sortGlobalEntries (entries.filter fun entry =>
      entry.kind == "global" && entry.moduleName == imported)).map fun entry => entry.id

private def declarationCount (modules : List DecodedModule) : Nat :=
  modules.foldl (fun count module => count + module.declarations.length) 0

private def globalEntryMatches (entries : List DecodedNameEntry)
    (module : DecodedModule) (declaration : DecodedDeclaration) : Bool :=
  entries.any fun entry =>
    entry.kind == "global" &&
    entry.moduleName == module.moduleName &&
    entry.declarationName == declaration.declarationName &&
    entry.id == declaration.source.name

private def globalEntryHasDeclaration (modules : List DecodedModule)
    (entry : DecodedNameEntry) : Bool :=
  modules.any fun module =>
    module.moduleName == entry.moduleName &&
    module.declarations.any fun declaration =>
      declaration.source.name == entry.id &&
      declaration.declarationName == entry.declarationName

private def expressionBinderPaths (path : List String) :
    SourceExpr → List (List String × CertName)
  | .rational _ => []
  | .boolean _ => []
  | .variable _ => []
  | .add left right =>
      expressionBinderPaths (path ++ ["left"]) left ++
      expressionBinderPaths (path ++ ["right"]) right
  | .multiply left right =>
      expressionBinderPaths (path ++ ["left"]) left ++
      expressionBinderPaths (path ++ ["right"]) right
  | .equal left right =>
      expressionBinderPaths (path ++ ["left"]) left ++
      expressionBinderPaths (path ++ ["right"]) right
  | .apply fn arg =>
      expressionBinderPaths (path ++ ["function"]) fn ++
      expressionBinderPaths (path ++ ["argument"]) arg
  | .lambda parameter _ body =>
      [(path ++ ["lambda_parameter"], parameter)] ++
      expressionBinderPaths (path ++ ["lambda_body"]) body
  | .letIn binder _ value body =>
      [(path ++ ["let_name"], binder)] ++
      expressionBinderPaths (path ++ ["let_value"]) value ++
      expressionBinderPaths (path ++ ["let_body"]) body

private def declarationBinderPaths (declaration : DecodedDeclaration) :
    List (List String × CertName) :=
  match declaration.kind, declaration.source.value with
  | "function", .lambda parameter _ body =>
      [(["function_parameter"], parameter)] ++
      expressionBinderPaths ["function_body"] body
  | "value", expression => expressionBinderPaths [] expression
  | _, _ => []

private def usedBinderKeys (modules : List DecodedModule) :
    List (String × String × List String × CertName) :=
  modules.flatMap fun module =>
    module.declarations.flatMap fun declaration =>
      (declarationBinderPaths declaration).map fun item =>
        (module.moduleName, declaration.declarationName, item.1, item.2)


private def globalEntryBefore (left right : DecodedNameEntry) : Bool :=
  if left.moduleName == right.moduleName then
    left.declarationName < right.declarationName
  else
    left.moduleName < right.moduleName

private def insertGlobalByKey (entry : DecodedNameEntry) :
    List DecodedNameEntry → List DecodedNameEntry
  | [] => [entry]
  | head :: tail =>
      if globalEntryBefore entry head then entry :: head :: tail
      else head :: insertGlobalByKey entry tail

private def sortGlobalEntriesByKey (entries : List DecodedNameEntry) : List DecodedNameEntry :=
  entries.foldl (fun sorted entry => insertGlobalByKey entry sorted) []

private def lexLessStrings : List String → List String → Bool
  | [], [] => false
  | [], _ :: _ => true
  | _ :: _, [] => false
  | left :: leftTail, right :: rightTail =>
      if left == right then lexLessStrings leftTail rightTail else left < right

private def binderEntryBefore (left right : DecodedNameEntry) : Bool :=
  if left.moduleName != right.moduleName then left.moduleName < right.moduleName
  else if left.declarationName != right.declarationName then left.declarationName < right.declarationName
  else lexLessStrings left.binderPath right.binderPath

private def insertBinderEntry (entry : DecodedNameEntry) :
    List DecodedNameEntry → List DecodedNameEntry
  | [] => [entry]
  | head :: tail =>
      if binderEntryBefore entry head then entry :: head :: tail
      else head :: insertBinderEntry entry tail

private def sortBinderEntries (entries : List DecodedNameEntry) : List DecodedNameEntry :=
  entries.foldl (fun sorted entry => insertBinderEntry entry sorted) []

private partial def visitModuleOrder
    (modules : List DecodedModule) (current : String)
    (visited ordered : List String) : List String × List String := Id.run do
  if visited.contains current then
    return (visited, ordered)
  let some module := moduleByName modules current |
    return (visited, ordered)
  let mut seen := current :: visited
  let mut result := ordered
  for imported in module.imports do
    let (nextSeen, nextResult) := visitModuleOrder modules imported seen result
    seen := nextSeen
    result := nextResult
  return (seen, result ++ [current])

private def canonicalModuleOrder
    (modules : List DecodedModule) (rootModule : String) : List String :=
  (visitModuleOrder modules rootModule [] []).2


private def asciiLetter (char : Char) : Bool :=
  decide (('A' <= char ∧ char <= 'Z') ∨ ('a' <= char ∧ char <= 'z'))

private def asciiDigit (char : Char) : Bool :=
  decide ('0' <= char ∧ char <= '9')

private def validSourceIdentifier (value : String) : Bool :=
  match value.toList with
  | [] => false
  | first :: rest =>
      let validStart := asciiLetter first || first == '_'
      let validRest := rest.all fun char =>
        asciiLetter char || asciiDigit char || char == '_'
      let reserved := [
        "module", "import", "let", "fn", "run",
        "lambda", "in", "true", "false"
      ].contains value
      decide (value.length <= 128) && validStart && validRest && !reserved

private def binderEntryAt
    (entriesById : Array DecodedNameEntry)
    (moduleName declarationName : String)
    (binderId : CertName)
    (path : List String) : Except String DecodedNameEntry := do
  let some entry := entriesById[binderId]? |
    throw "lexical binder identifier is outside the name table"
  if entry.kind != "binder" ||
      entry.moduleName != moduleName ||
      entry.declarationName != declarationName ||
      entry.binderPath != path then
    throw "lexical binder ID does not match its structural path"
  pure entry

/--
A name-table entry is a visible global candidate exactly when it is a global
declaration, its declaration spelling matches, and its module is local or
directly imported by the requesting module.
-/
def visibleGlobalEntry
    (module : DecodedModule) (spelling : String)
    (entry : DecodedNameEntry) : Bool :=
  entry.kind == "global" &&
  entry.declarationName == spelling &&
  (entry.moduleName == module.moduleName || module.imports.contains entry.moduleName)

def visibleGlobalEntries
    (entries : List DecodedNameEntry)
    (module : DecodedModule)
    (spelling : String) : List DecodedNameEntry :=
  entries.filter (visibleGlobalEntry module spelling)

theorem mem_visibleGlobalEntries_iff
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry} :
    entry ∈ visibleGlobalEntries entries module spelling ↔
      entry ∈ entries ∧ visibleGlobalEntry module spelling entry = true := by
  simp [visibleGlobalEntries, List.mem_filter]

theorem visibleGlobalEntries_kind
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling) :
    entry.kind == "global" := by
  have filtered := (mem_visibleGlobalEntries_iff.mp member).2
  simp [visibleGlobalEntry] at filtered
  simp [filtered.1.1]

theorem visibleGlobalEntries_spelling
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling) :
    entry.declarationName == spelling := by
  have filtered := (mem_visibleGlobalEntries_iff.mp member).2
  simp [visibleGlobalEntry] at filtered
  simp [filtered.1.2]

theorem visibleGlobalEntries_module
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling) :
    entry.moduleName == module.moduleName ||
      module.imports.contains entry.moduleName := by
  have filtered := (mem_visibleGlobalEntries_iff.mp member).2
  simp [visibleGlobalEntry] at filtered
  rcases filtered.2 with localEntry | importedEntry
  · simp [localEntry]
  · simp [importedEntry]

private def validVisibleNamespace
    (entries : List DecodedNameEntry)
    (module : DecodedModule) : Bool :=
  let importedNames := (entries.filter fun entry =>
    entry.kind == "global" && module.imports.contains entry.moduleName
  ).map fun entry => entry.declarationName
  let localNames := (entries.filter fun entry =>
    entry.kind == "global" && entry.moduleName == module.moduleName
  ).map fun entry => entry.declarationName
  decide importedNames.Nodup &&
    localNames.all fun name => !(importedNames.contains name)

private def validateVariableResolution
    (entries : List DecodedNameEntry)
    (module : DecodedModule)
    (lexical : List (String × CertName))
    (json : Json) : Except String Unit := do
  let identifier ← natField json "name"
  let spelling ← stringField json "spelling"
  if !validSourceIdentifier spelling then
    throw "variable occurrence has an invalid source identifier spelling"
  let visibleGlobalIds :=
    (visibleGlobalEntries entries module spelling).map fun entry => entry.id
  let resolved := resolveSourceName spelling lexical visibleGlobalIds
  if sourceNameIdMatches identifier resolved then
    pure ()
  else
    throw "variable identifier does not match its source-name resolution"

private partial def validateResolvedExpressionNames
    (entries : List DecodedNameEntry)
    (entriesById : Array DecodedNameEntry)
    (module : DecodedModule)
    (declarationName : String)
    (path : List String)
    (lexical : List (String × CertName))
    (json : Json) : Except String Unit := do
  let tag ← stringField json "tag"
  match tag with
  | "rational" => pure ()
  | "boolean" => pure ()
  | "variable" => validateVariableResolution entries module lexical json
  | "add" =>
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["left"]) lexical (← field json "left")
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["right"]) lexical (← field json "right")
  | "multiply" =>
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["left"]) lexical (← field json "left")
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["right"]) lexical (← field json "right")
  | "equal" =>
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["left"]) lexical (← field json "left")
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["right"]) lexical (← field json "right")
  | "apply" =>
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["function"]) lexical (← field json "function")
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["argument"]) lexical (← field json "argument")
  | "lambda" => do
      let parameter ← natField json "parameter"
      let binder ← binderEntryAt entriesById module.moduleName declarationName
        parameter (path ++ ["lambda_parameter"])
      let body ← field json "body"
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["lambda_body"]) ((binder.spelling, binder.id) :: lexical) body
  | "letIn" => do
      let value ← field json "value"
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["let_value"]) lexical value
      let name ← natField json "name"
      let binder ← binderEntryAt entriesById module.moduleName declarationName
        name (path ++ ["let_name"])
      let body ← field json "body"
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["let_body"]) ((binder.spelling, binder.id) :: lexical) body
  | _ => throw s!"unknown expression tag during source-name validation: {tag}"

private def validateDeclarationNameResolution
    (entries : List DecodedNameEntry)
    (entriesById : Array DecodedNameEntry)
    (module : DecodedModule)
    (declaration : DecodedDeclaration) : Except String Unit := do
  if declaration.kind == "function" then
    let parameter ← natField declaration.valueJson "parameter"
    let binder ← binderEntryAt entriesById module.moduleName declaration.declarationName
      parameter ["function_parameter"]
    let body ← field declaration.valueJson "body"
    validateResolvedExpressionNames entries entriesById module declaration.declarationName
      ["function_body"] [(binder.spelling, binder.id)] body
  else
    validateResolvedExpressionNames entries entriesById module declaration.declarationName
      [] [] declaration.valueJson

private def validateSourceNameResolution
    (document : DecodedDocument) : Except String Unit := do
  let entriesById := document.nameTable.toArray
  for module in document.modules do
    if !validVisibleNamespace document.nameTable module then
      throw s!"module namespace is ambiguous or shadows a direct import: {module.moduleName}"
    for declaration in module.declarations do
      validateDeclarationNameResolution document.nameTable entriesById module declaration

private def namespaceCollisionEntries : List DecodedNameEntry :=
  [ { id := 0, kind := "global", moduleName := "left.lib",
      declarationName := "shared", spelling := "shared", binderPath := [] },
    { id := 1, kind := "global", moduleName := "right.lib",
      declarationName := "shared", spelling := "shared", binderPath := [] } ]

private def namespaceCollisionModule : DecodedModule :=
  { moduleName := "app.main", imports := ["left.lib", "right.lib"],
    externalNames := [], declarations := [], orderedDeclarations := [],
    certificate := { declaredNodes := [], dependencyEdges := [], orderedDeclarations := [] } }

example : validVisibleNamespace namespaceCollisionEntries namespaceCollisionModule = false := by
  decide

private def localShadowEntries : List DecodedNameEntry :=
  [ { id := 0, kind := "global", moduleName := "library.math",
      declarationName := "offset", spelling := "offset", binderPath := [] },
    { id := 1, kind := "global", moduleName := "app.main",
      declarationName := "offset", spelling := "offset", binderPath := [] } ]

private def localShadowModule : DecodedModule :=
  { moduleName := "app.main", imports := ["library.math"],
    externalNames := [], declarations := [], orderedDeclarations := [],
    certificate := { declaredNodes := [], dependencyEdges := [], orderedDeclarations := [] } }

example : validVisibleNamespace localShadowEntries localShadowModule = false := by
  decide

private def validNameTable (document : DecodedDocument) : Bool := Id.run do
  let entries := document.nameTable
  let ids := entries.map fun entry => entry.id
  if ids != List.range entries.length then return false

  let globals := entries.filter fun entry => entry.kind == "global"
  let binders := entries.filter fun entry => entry.kind == "binder"
  if !(globals.all fun entry => validSourceIdentifier entry.declarationName) then return false
  if !(binders.all fun entry => validSourceIdentifier entry.spelling) then return false
  let globalKeys := globals.map fun entry => (entry.moduleName, entry.declarationName)
  let binderKeys := binders.map fun entry =>
    (entry.moduleName, entry.declarationName, entry.binderPath)
  if !(decide globalKeys.Nodup) then return false
  if !(decide binderKeys.Nodup) then return false
  let globalCount := globals.length
  let canonicalTableIds :=
    (sortGlobalEntriesByKey globals ++ sortBinderEntries binders).map fun entry => entry.id
  if canonicalTableIds != ids then return false

  let totalDeclarations := declarationCount document.modules
  if globalCount != totalDeclarations then return false
  if !(globals.all fun entry => entry.id < globalCount) then return false
  if !(binders.all fun entry => entry.id >= globalCount) then return false
  if !(globals.all fun entry => globalEntryHasDeclaration document.modules entry) then return false
  if !(document.modules.all fun module =>
      module.declarations.all fun declaration =>
        globalEntryMatches entries module declaration) then return false

  if !(document.modules.all fun module =>
      module.declarations.all declarationKindValid) then return false
  let recordedBinderKeys := binders.map fun entry =>
    (entry.moduleName, entry.declarationName, entry.binderPath, entry.id)
  let actualBinderKeys := usedBinderKeys document.modules
  if recordedBinderKeys.length != actualBinderKeys.length then return false
  if !(recordedBinderKeys.all fun key => actualBinderKeys.contains key) then return false
  if !(actualBinderKeys.all fun key => recordedBinderKeys.contains key) then return false
  return true

private def sameDeclarationRecord
    (left right : DecodedDeclaration) : Bool :=
  decide (left.source = right.source) &&
  left.declarationName == right.declarationName &&
  left.kind == right.kind &&
  left.valueJson.compress == right.valueJson.compress

private def validModuleRecords (document : DecodedDocument) : Bool := Id.run do
  if document.moduleOrder.length > maxModules then return false
  if document.modules.length != document.moduleOrder.length then return false
  if !(decide document.moduleOrder.Nodup) then return false
  let moduleNames := document.modules.map fun module => module.moduleName
  if moduleNames != document.moduleOrder then return false
  if document.moduleOrder.getLast? != some document.rootModule then return false
  if document.moduleOrder.isEmpty then return false
  if declarationCount document.modules > maxDeclarations then return false
  if document.moduleOrder != canonicalModuleOrder document.modules document.rootModule then
    return false

  for module in document.modules do
    let declarationNames := module.declarations.map fun declaration => declaration.declarationName
    if !(strictlySortedStrings declarationNames) then return false
    if module.orderedDeclarations.length != module.declarations.length then return false
    let orderedSources := module.orderedDeclarations.map fun declaration => declaration.source
    if orderedSources != module.certificate.orderedDeclarations then return false
    if !(module.orderedDeclarations.all fun ordered =>
      module.declarations.any fun original => sameDeclarationRecord ordered original) then
      return false
    if !(strictlySortedStrings module.imports) then return false
    if !(decide module.imports.Nodup) then return false
    if !(module.imports.all fun imported =>
      match findStringIndex document.moduleOrder imported, findStringIndex document.moduleOrder module.moduleName with
      | some importedIndex, some moduleIndex => importedIndex < moduleIndex
      | _, _ => false) then return false
    if !(module.imports.all fun imported => (moduleByName document.modules imported).isSome) then
      return false
    if module.externalNames != expectedExternalIds document.nameTable module.imports then
      return false
    if !(checkResolverOrderCertificate module.externalNames
        (module.declarations.map fun declaration => declaration.source)
        module.certificate) then return false
  return true

def decodeResolverOrderDocument (raw : String) : Except String DecodedDocument := do
  let json ← parseCanonicalJson raw
  let document ← decodeDocument json
  if document.modules.length > maxModules then
    throw s!"module count exceeds {maxModules}"
  if document.nameTable.length > maxNameEntries then
    throw s!"name-table size exceeds {maxNameEntries}"
  if !(validNameTable document) then
    throw "resolver certificate name table is inconsistent"
  if !(validModuleRecords document) then
    throw "resolver certificate module graph or order is inconsistent"
  validateSourceNameResolution document
  pure document

end ResolverCertificateJson
end Arithion
