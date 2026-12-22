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

/--
Canonical global IDs exposed by a module's direct imports. Each imported
module contributes its global declarations sorted by declaration spelling;
the imports themselves are consumed in their validated canonical order.
Transitive imports are not traversed.
-/
def expectedDirectImportIds
    (entries : List DecodedNameEntry) (imports : List String) : List CertName :=
  imports.flatMap fun imported =>
    (sortGlobalEntries (entries.filter fun entry =>
      entry.kind == "global" && entry.moduleName == imported)).map fun entry => entry.id

private def moduleExternalNamesMatch
    (entries : List DecodedNameEntry) (module : DecodedModule) : Bool :=
  decide (module.externalNames = expectedDirectImportIds entries module.imports)

private def declarationCount (modules : List DecodedModule) : Nat :=
  modules.foldl (fun count module => count + module.declarations.length) 0

/--
A global name-table entry is the certified numeric identity of a module
declaration.
-/
abbrev GlobalNameEntryMatches
    (entry : DecodedNameEntry)
    (module : DecodedModule)
    (declaration : DecodedDeclaration) : Prop :=
  entry.kind = "global" ∧
  entry.moduleName = module.moduleName ∧
  entry.declarationName = declaration.declarationName ∧
  entry.spelling = declaration.declarationName ∧
  entry.id = declaration.source.name

private def globalEntryMatches (entries : List DecodedNameEntry)
    (module : DecodedModule) (declaration : DecodedDeclaration) : Bool :=
  entries.any fun entry => decide (GlobalNameEntryMatches entry module declaration)

private def moduleHasGlobalEntryOrigin
    (entry : DecodedNameEntry) (module : DecodedModule) : Bool :=
  decide (module.moduleName = entry.moduleName) &&
    module.declarations.any fun declaration =>
      decide (GlobalNameEntryMatches entry module declaration)

private def globalEntryHasDeclaration (modules : List DecodedModule)
    (entry : DecodedNameEntry) : Bool :=
  modules.any (moduleHasGlobalEntryOrigin entry)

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

/--
Every structural lexical binder site in the decoded module declarations,
recorded by module, declaration, path, and numeric binder ID.
-/
def structuralBinderKeys (modules : List DecodedModule) :
    List (String × String × List String × CertName) :=
  modules.flatMap fun module =>
    module.declarations.flatMap fun declaration =>
      (declarationBinderPaths declaration).map fun item =>
        (module.moduleName, declaration.declarationName, item.1, item.2)

/-- All binder name-table entries, preserving their certificate order. -/
def binderNameEntries (entries : List DecodedNameEntry) : List DecodedNameEntry :=
  entries.filter fun entry => entry.kind == "binder"

/--
The structural key of each binder name-table entry. The key carries the exact
module/declaration owner, structural path, and numeric ID.
-/
def binderNameKeys
    (entries : List DecodedNameEntry) :
    List (String × String × List String × CertName) :=
  (binderNameEntries entries).map fun entry =>
    (entry.moduleName, entry.declarationName, entry.binderPath, entry.id)

/-- Binder-site keys without the numeric ID, used to state path uniqueness. -/
def binderNameSiteKeys
    (entries : List DecodedNameEntry) :
    List (String × String × List String) :=
  (binderNameEntries entries).map fun entry =>
    (entry.moduleName, entry.declarationName, entry.binderPath)

/--
The accepted binder table is exactly the set of structural binder sites in
the decoded declarations. Each module/declaration/path site is unique;
cardinality and membership are checked in both directions.
-/
def validBinderNameTableCorrespondence (document : DecodedDocument) : Bool :=
  let recorded := binderNameKeys document.nameTable
  let actual := structuralBinderKeys document.modules
  decide (binderNameSiteKeys document.nameTable).Nodup &&
    (decide (recorded.length = actual.length) &&
      (recorded.all (fun key => decide (key ∈ actual)) &&
        actual.all (fun key => decide (key ∈ recorded))))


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

def globalNameEntries (entries : List DecodedNameEntry) :
    List DecodedNameEntry :=
  entries.filter fun entry => entry.kind == "global"

/-- Stable module/declaration keys for all global name-table entries. -/
def globalNameKeys (entries : List DecodedNameEntry) : List (String × String) :=
  (globalNameEntries entries).map fun entry => (entry.moduleName, entry.declarationName)

private def importedGlobalEntries
    (entries : List DecodedNameEntry) (module : DecodedModule) : List DecodedNameEntry :=
  entries.filter fun entry =>
    entry.kind == "global" && module.imports.contains entry.moduleName

private def localGlobalEntries
    (entries : List DecodedNameEntry) (module : DecodedModule) : List DecodedNameEntry :=
  entries.filter fun entry =>
    entry.kind == "global" && entry.moduleName == module.moduleName

private def importedGlobalNames
    (entries : List DecodedNameEntry) (module : DecodedModule) : List String :=
  (importedGlobalEntries entries module).map fun entry => entry.declarationName

private def localGlobalNames
    (entries : List DecodedNameEntry) (module : DecodedModule) : List String :=
  (localGlobalEntries entries module).map fun entry => entry.declarationName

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

private theorem visibleGlobalEntries_scope
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling) :
    entry.moduleName = module.moduleName ∨ entry.moduleName ∈ module.imports := by
  have scope := visibleGlobalEntries_module member
  simpa using scope

private theorem visibleGlobalEntries_mem_globalNameEntries
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling) :
    entry ∈ globalNameEntries entries := by
  have inEntries := (mem_visibleGlobalEntries_iff.mp member).1
  have isGlobal := visibleGlobalEntries_kind member
  simp [globalNameEntries, inEntries, isGlobal]

private theorem visibleGlobalEntries_mem_importedGlobalEntries
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling)
    (importedModule : entry.moduleName ∈ module.imports) :
    entry ∈ importedGlobalEntries entries module := by
  have inEntries := (mem_visibleGlobalEntries_iff.mp member).1
  have isGlobal := visibleGlobalEntries_kind member
  simp [importedGlobalEntries, inEntries, isGlobal, importedModule]

private theorem visibleGlobalEntries_mem_localGlobalEntries
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling)
    (localModule : entry.moduleName = module.moduleName) :
    entry ∈ localGlobalEntries entries module := by
  have inEntries := (mem_visibleGlobalEntries_iff.mp member).1
  have isGlobal := visibleGlobalEntries_kind member
  simp [localGlobalEntries, inEntries, isGlobal, localModule]

private theorem visibleGlobalEntries_importedName_mem
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling)
    (importedModule : entry.moduleName ∈ module.imports) :
    entry.declarationName ∈ importedGlobalNames entries module := by
  apply List.mem_map.mpr
  exact ⟨entry, visibleGlobalEntries_mem_importedGlobalEntries member importedModule, rfl⟩

private theorem visibleGlobalEntries_localName_mem
    {entries : List DecodedNameEntry} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (member : entry ∈ visibleGlobalEntries entries module spelling)
    (localModule : entry.moduleName = module.moduleName) :
    entry.declarationName ∈ localGlobalNames entries module := by
  apply List.mem_map.mpr
  exact ⟨entry, visibleGlobalEntries_mem_localGlobalEntries member localModule, rfl⟩

private theorem nodupMap_injective
    {α β : Type} [DecidableEq β]
    {values : List α} {function : α → β}
    (mapNodup : (values.map function).Nodup)
    {left right : α}
    (leftMember : left ∈ values)
    (rightMember : right ∈ values)
    (sameKey : function left = function right) :
    left = right := by
  induction values generalizing left right sameKey with
  | nil =>
      simp at leftMember
  | cons head tail ih =>
      have nodupParts := List.nodup_cons.mp mapNodup
      rcases List.mem_cons.mp leftMember with leftHead | leftTail
      · subst left
        rcases List.mem_cons.mp rightMember with rightHead | rightTail
        · subst right
          rfl
        · have duplicate : function head ∈ tail.map function :=
            List.mem_map.mpr ⟨right, rightTail, sameKey.symm⟩
          exact False.elim (nodupParts.1 duplicate)
      · rcases List.mem_cons.mp rightMember with rightHead | rightTail
        · subst right
          have duplicate : function head ∈ tail.map function :=
            List.mem_map.mpr ⟨left, leftTail, sameKey⟩
          exact False.elim (nodupParts.1 duplicate)
        · exact ih nodupParts.2 leftTail rightTail sameKey

/--
A module has an unambiguous visible global namespace when imported global
spellings are pairwise distinct and no local global shadows an imported one.
-/
def validVisibleNamespace
    (entries : List DecodedNameEntry)
    (module : DecodedModule) : Bool :=
  decide (importedGlobalNames entries module).Nodup &&
    (localGlobalNames entries module).all fun name =>
      decide (name ∉ importedGlobalNames entries module)

private theorem listAllTrue_of_mem
    {α : Type} {values : List α} {predicate : α → Bool}
    (checked : values.all predicate = true) :
    ∀ value, value ∈ values → predicate value = true := by
  induction values with
  | nil =>
      intro value member
      simp at member
  | cons head tail ih =>
      simp only [List.all_cons] at checked
      have headChecked : predicate head = true := by
        cases result : predicate head with
        | false => simp [result] at checked
        | true => rfl
      have tailChecked : tail.all predicate = true := by
        simpa [headChecked] using checked
      intro value member
      rcases List.mem_cons.mp member with same | later
      · subst value
        exact headChecked
      · exact ih tailChecked value later

private theorem listAnyTrue_exists
    {α : Type} {values : List α} {predicate : α → Bool}
    (checked : values.any predicate = true) :
    ∃ value, value ∈ values ∧ predicate value = true := by
  induction values with
  | nil =>
      simp at checked
  | cons head tail ih =>
      simp only [List.any_cons, Bool.or_eq_true] at checked
      rcases checked with headChecked | tailChecked
      · exact ⟨head, by simp, headChecked⟩
      · obtain ⟨value, member, result⟩ := ih tailChecked
        exact ⟨value, by simp [member], result⟩

private theorem globalEntryMatches_witness
    {entries : List DecodedNameEntry}
    {module : DecodedModule} {declaration : DecodedDeclaration}
    (checked : globalEntryMatches entries module declaration = true) :
    ∃ entry, entry ∈ entries ∧ GlobalNameEntryMatches entry module declaration := by
  obtain ⟨entry, member, matched⟩ := listAnyTrue_exists checked
  exact ⟨entry, member, of_decide_eq_true matched⟩

private theorem globalEntryHasDeclaration_witness
    {modules : List DecodedModule} {entry : DecodedNameEntry}
    (checked : globalEntryHasDeclaration modules entry = true) :
    ∃ module, module ∈ modules ∧
      module.moduleName = entry.moduleName ∧
      ∃ declaration, declaration ∈ module.declarations ∧
        GlobalNameEntryMatches entry module declaration := by
  obtain ⟨module, moduleMember, moduleChecked⟩ := listAnyTrue_exists checked
  have moduleParts :
      decide (module.moduleName = entry.moduleName) = true ∧
      module.declarations.any
        (fun declaration => decide (GlobalNameEntryMatches entry module declaration)) = true := by
    simpa [globalEntryHasDeclaration, moduleHasGlobalEntryOrigin] using moduleChecked
  have moduleName := of_decide_eq_true moduleParts.1
  obtain ⟨declaration, declarationMember, declarationChecked⟩ :=
    listAnyTrue_exists moduleParts.2
  exact ⟨module, moduleMember, moduleName, declaration, declarationMember,
    of_decide_eq_true declarationChecked⟩

private theorem validVisibleNamespace_importedNames_nodup
    (entries : List DecodedNameEntry) (module : DecodedModule)
    (checked : validVisibleNamespace entries module = true) :
    (importedGlobalNames entries module).Nodup := by
  unfold validVisibleNamespace at checked
  have firstChecked :
      decide (importedGlobalNames entries module).Nodup = true := by
    cases result : decide (importedGlobalNames entries module).Nodup with
    | false => simp [result] at checked
    | true => rfl
  exact of_decide_eq_true firstChecked

private theorem validVisibleNamespace_localNames_disjoint
    (entries : List DecodedNameEntry) (module : DecodedModule)
    (checked : validVisibleNamespace entries module = true) :
    ∀ name, name ∈ localGlobalNames entries module →
      name ∉ importedGlobalNames entries module := by
  unfold validVisibleNamespace at checked
  have allChecked :
      (localGlobalNames entries module).all
        (fun name => decide (name ∉ importedGlobalNames entries module)) = true := by
    cases result : decide (importedGlobalNames entries module).Nodup with
    | false => simp [result] at checked
    | true => simpa [result] using checked
  intro name localMember
  have checkedName := listAllTrue_of_mem allChecked name localMember
  exact of_decide_eq_true checkedName

/--
A variable occurrence accepted by the v2 source-name validator. The record
retains the exact JSON traversal path and the lexical/global environment used
for resolution, together with the proposition establishing the selected ID.
-/
structure ResolvedVariableOccurrence where
  moduleName : String
  declarationName : String
  expressionPath : List String
  spelling : String
  identifier : CertName
  lexical : List (String × CertName)
  visibleGlobalIds : List CertName
  resolution : SourceNameResolution spelling identifier lexical visibleGlobalIds

/-- Every accepted variable occurrence re-resolves to its supplied ID. -/
theorem resolvedVariableOccurrence_resolves
    (occurrence : ResolvedVariableOccurrence) :
    resolveSourceName occurrence.spelling occurrence.lexical
      occurrence.visibleGlobalIds = some occurrence.identifier :=
  resolveSourceName_complete occurrence.resolution

/-- A stable key for one variable occurrence in a module declaration. -/
abbrev VariableOccurrenceKey :=
  String × String × List String × CertName

/--
Variable occurrence paths and numeric IDs in a decoded source expression.
The traversal order matches the JSON expression traversal.
-/
def sourceExpressionVariableKeys (path : List String) :
    SourceExpr → List (List String × CertName)
  | .rational _ => []
  | .boolean _ => []
  | .variable identifier => [(path, identifier)]
  | .add left right =>
      sourceExpressionVariableKeys (path ++ ["left"]) left ++
      sourceExpressionVariableKeys (path ++ ["right"]) right
  | .multiply left right =>
      sourceExpressionVariableKeys (path ++ ["left"]) left ++
      sourceExpressionVariableKeys (path ++ ["right"]) right
  | .equal left right =>
      sourceExpressionVariableKeys (path ++ ["left"]) left ++
      sourceExpressionVariableKeys (path ++ ["right"]) right
  | .apply fn arg =>
      sourceExpressionVariableKeys (path ++ ["function"]) fn ++
      sourceExpressionVariableKeys (path ++ ["argument"]) arg
  | .lambda _ _ body =>
      sourceExpressionVariableKeys (path ++ ["lambda_body"]) body
  | .letIn _ _ value body =>
      sourceExpressionVariableKeys (path ++ ["let_value"]) value ++
      sourceExpressionVariableKeys (path ++ ["let_body"]) body

/-- Variable paths/IDs for one decoded declaration in its owner module. -/
def decodedDeclarationVariableKeys
    (moduleName : String) (declaration : DecodedDeclaration) :
    List VariableOccurrenceKey :=
  match declaration.kind, declaration.source.value with
  | "function", .lambda _ _ body =>
      (sourceExpressionVariableKeys ["function_body"] body).map fun item =>
        (moduleName, declaration.declarationName, item.1, item.2)
  | "value", expression =>
      (sourceExpressionVariableKeys [] expression).map fun item =>
        (moduleName, declaration.declarationName, item.1, item.2)
  | _, _ => []

/-- Variable paths/IDs from all decoded modules and declarations. -/
def decodedDocumentVariableKeys (document : DecodedDocument) :
    List VariableOccurrenceKey :=
  document.modules.flatMap fun module =>
    module.declarations.flatMap fun declaration =>
      decodedDeclarationVariableKeys module.moduleName declaration

/-- Variable paths/IDs retained by the JSON name-resolution traversal. -/
def resolvedVariableOccurrenceKeys
    (occurrences : List ResolvedVariableOccurrence) :
    List VariableOccurrenceKey :=
  occurrences.map fun occurrence =>
    (occurrence.moduleName, occurrence.declarationName,
      occurrence.expressionPath, occurrence.identifier)

/--
A successful name-resolution pass returns occurrence records whose ordered
module/declaration/path/ID keys are exactly those of the decoded SourceExpr
trees. The equality preserves multiplicity and traversal order.
-/
structure ValidatedVariableOccurrences (document : DecodedDocument) where
  occurrences : List ResolvedVariableOccurrence
  exactPathIdCorrespondence :
    resolvedVariableOccurrenceKeys occurrences = decodedDocumentVariableKeys document

/-- Projection theorem for the exact decoded-expression occurrence contract. -/
theorem validatedVariableOccurrences_pathIdCorrespondence
    {document : DecodedDocument}
    (evidence : ValidatedVariableOccurrences document) :
    resolvedVariableOccurrenceKeys evidence.occurrences =
      decodedDocumentVariableKeys document :=
  evidence.exactPathIdCorrespondence

private def validateVariableResolution
    (entries : List DecodedNameEntry)
    (module : DecodedModule)
    (declarationName : String)
    (path : List String)
    (lexical : List (String × CertName))
    (json : Json) : Except String ResolvedVariableOccurrence := do
  let identifier ← natField json "name"
  let spelling ← stringField json "spelling"
  if !validSourceIdentifier spelling then
    throw "variable occurrence has an invalid source identifier spelling"
  let visibleGlobalIds :=
    (visibleGlobalEntries entries module spelling).map fun entry => entry.id
  let resolved := resolveSourceName spelling lexical visibleGlobalIds
  if checked : sourceNameIdMatches identifier resolved then
    have resolution : SourceNameResolution spelling identifier lexical visibleGlobalIds :=
      sourceNameIdMatches_sound (by simpa [resolved] using checked)
    pure {
      moduleName := module.moduleName
      declarationName := declarationName
      expressionPath := path
      spelling := spelling
      identifier := identifier
      lexical := lexical
      visibleGlobalIds := visibleGlobalIds
      resolution := resolution
    }
  else
    throw "variable identifier does not match its source-name resolution"

private partial def validateResolvedExpressionNames
    (entries : List DecodedNameEntry)
    (entriesById : Array DecodedNameEntry)
    (module : DecodedModule)
    (declarationName : String)
    (path : List String)
    (lexical : List (String × CertName))
    (json : Json) : Except String (List ResolvedVariableOccurrence) := do
  let tag ← stringField json "tag"
  match tag with
  | "rational" => pure []
  | "boolean" => pure []
  | "variable" => do
      let occurrence ← validateVariableResolution
        entries module declarationName path lexical json
      pure [occurrence]
  | "add" => do
      let leftOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["left"]) lexical (← field json "left")
      let rightOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["right"]) lexical (← field json "right")
      pure (leftOccurrences ++ rightOccurrences)
  | "multiply" => do
      let leftOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["left"]) lexical (← field json "left")
      let rightOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["right"]) lexical (← field json "right")
      pure (leftOccurrences ++ rightOccurrences)
  | "equal" => do
      let leftOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["left"]) lexical (← field json "left")
      let rightOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["right"]) lexical (← field json "right")
      pure (leftOccurrences ++ rightOccurrences)
  | "apply" => do
      let functionOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["function"]) lexical (← field json "function")
      let argumentOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["argument"]) lexical (← field json "argument")
      pure (functionOccurrences ++ argumentOccurrences)
  | "lambda" => do
      let parameter ← natField json "parameter"
      let binder ← binderEntryAt entriesById module.moduleName declarationName
        parameter (path ++ ["lambda_parameter"])
      let body ← field json "body"
      validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["lambda_body"]) ((binder.spelling, binder.id) :: lexical) body
  | "letIn" => do
      let value ← field json "value"
      let valueOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["let_value"]) lexical value
      let name ← natField json "name"
      let binder ← binderEntryAt entriesById module.moduleName declarationName
        name (path ++ ["let_name"])
      let body ← field json "body"
      let bodyOccurrences ← validateResolvedExpressionNames entries entriesById module declarationName
        (path ++ ["let_body"]) ((binder.spelling, binder.id) :: lexical) body
      pure (valueOccurrences ++ bodyOccurrences)
  | _ => throw s!"unknown expression tag during source-name validation: {tag}"

private def validateDeclarationNameResolution
    (entries : List DecodedNameEntry)
    (entriesById : Array DecodedNameEntry)
    (module : DecodedModule)
    (declaration : DecodedDeclaration) :
    Except String (List ResolvedVariableOccurrence) := do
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

/--
Return proof-carrying evidence for every variable occurrence in the decoded
declarations. Each item was checked with the same nearest-binder/unique-global
resolver used by the top-level certificate decoder.
-/
def validateSourceNameResolution
    (document : DecodedDocument) :
    Except String (ValidatedVariableOccurrences document) := do
  let entriesById := document.nameTable.toArray
  let mut occurrences : List ResolvedVariableOccurrence := []
  for module in document.modules do
    if !validVisibleNamespace document.nameTable module then
      throw s!"module namespace is ambiguous or shadows a direct import: {module.moduleName}"
    for declaration in module.declarations do
      let declarationOccurrences ←
        validateDeclarationNameResolution document.nameTable entriesById module declaration
      occurrences := occurrences ++ declarationOccurrences
  if correspondence : resolvedVariableOccurrenceKeys occurrences =
      decodedDocumentVariableKeys document then
    pure {
      occurrences := occurrences
      exactPathIdCorrespondence := correspondence
    }
  else
    throw "JSON variable occurrences do not match decoded source-expression paths and IDs"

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

private def distinctVisibleEntries : List DecodedNameEntry :=
  [ { id := 0, kind := "global", moduleName := "left.lib",
      declarationName := "leftName", spelling := "leftName", binderPath := [] },
    { id := 1, kind := "global", moduleName := "right.lib",
      declarationName := "rightName", spelling := "rightName", binderPath := [] },
    { id := 2, kind := "global", moduleName := "app.main",
      declarationName := "localName", spelling := "localName", binderPath := [] } ]

private def distinctVisibleModule : DecodedModule :=
  { moduleName := "app.main", imports := ["left.lib", "right.lib"],
    externalNames := [], declarations := [], orderedDeclarations := [],
    certificate := { declaredNodes := [], dependencyEdges := [], orderedDeclarations := [] } }

example : validVisibleNamespace distinctVisibleEntries distinctVisibleModule = true := by
  decide

private def validNameTableBody (document : DecodedDocument) : Bool := Id.run do
  let entries := document.nameTable
  let ids := entries.map fun entry => entry.id
  if ids != List.range entries.length then return false

  let globals := globalNameEntries entries
  let binders := binderNameEntries entries
  if !(globals.all fun entry => validSourceIdentifier entry.declarationName) then return false
  if !(binders.all fun entry => validSourceIdentifier entry.spelling) then return false
  let globalCount := globals.length
  let totalDeclarations := declarationCount document.modules
  if globalCount != totalDeclarations then return false
  if !(globals.all fun entry => entry.id < globalCount) then return false
  if !(binders.all fun entry => entry.id >= globalCount) then return false
  if !(document.modules.all fun module =>
      module.declarations.all declarationKindValid) then return false
  return true

/-- Global IDs in canonical (module path, declaration spelling) order. -/
def canonicalGlobalNameIds (entries : List DecodedNameEntry) : List CertName :=
  (sortGlobalEntriesByKey (globalNameEntries entries)).map fun entry => entry.id

/-- Binder IDs in canonical (module path, declaration spelling, structural path) order. -/
def canonicalBinderNameIds (entries : List DecodedNameEntry) : List CertName :=
  (sortBinderEntries (entries.filter fun entry => entry.kind == "binder")).map
    fun entry => entry.id

def globalNameCount (entries : List DecodedNameEntry) : Nat :=
  (globalNameEntries entries).length

/--
The canonical name-table ID allocation is contiguous: global declarations
occupy the initial range and lexical binders occupy the immediately following
range.
-/
def canonicalNameTableIdOrder (entries : List DecodedNameEntry) : Bool :=
  decide (canonicalGlobalNameIds entries = List.range (globalNameCount entries)) &&
  decide (canonicalBinderNameIds entries =
    (List.range entries.length).drop (globalNameCount entries))

/--
The accepted name table explicitly enforces global-key uniqueness, canonical
ID allocation, and exact correspondence with decoded module declarations.
-/
def validGlobalNameTableCorrespondence (document : DecodedDocument) : Bool :=
  (globalNameEntries document.nameTable).all
      (globalEntryHasDeclaration document.modules) &&
    document.modules.all (fun module =>
      module.declarations.all fun declaration =>
        globalEntryMatches document.nameTable module declaration)

def validNameTable (document : DecodedDocument) : Bool :=
  decide (globalNameKeys document.nameTable).Nodup &&
    (canonicalNameTableIdOrder document.nameTable &&
      (validGlobalNameTableCorrespondence document &&
        (validBinderNameTableCorrespondence document && validNameTableBody document)))

theorem validNameTable_canonicalIdSequences
    {document : DecodedDocument}
    (checked : validNameTable document = true) :
    canonicalGlobalNameIds document.nameTable =
        List.range (globalNameCount document.nameTable) ∧
      canonicalBinderNameIds document.nameTable =
        (List.range document.nameTable.length).drop (globalNameCount document.nameTable) := by
  have orderChecked : canonicalNameTableIdOrder document.nameTable = true := by
    unfold validNameTable at checked
    cases keyResult : decide (globalNameKeys document.nameTable).Nodup with
    | false => simp [keyResult] at checked
    | true =>
      cases orderResult : canonicalNameTableIdOrder document.nameTable with
      | false => simp [keyResult, orderResult] at checked
      | true => rfl
  have globalChecked :
      decide (canonicalGlobalNameIds document.nameTable =
        List.range (globalNameCount document.nameTable)) = true := by
    unfold canonicalNameTableIdOrder at orderChecked
    cases result : decide (canonicalGlobalNameIds document.nameTable =
        List.range (globalNameCount document.nameTable)) with
    | false => simp [result] at orderChecked
    | true => rfl
  have binderChecked :
      decide (canonicalBinderNameIds document.nameTable =
        (List.range document.nameTable.length).drop
          (globalNameCount document.nameTable)) = true := by
    unfold canonicalNameTableIdOrder at orderChecked
    rw [globalChecked] at orderChecked
    simpa using orderChecked
  exact ⟨of_decide_eq_true globalChecked, of_decide_eq_true binderChecked⟩

theorem validNameTable_binderKeyCorrespondence
    {document : DecodedDocument}
    (checked : validNameTable document = true) :
    (binderNameSiteKeys document.nameTable).Nodup ∧
    (∀ key, key ∈ binderNameKeys document.nameTable →
      key ∈ structuralBinderKeys document.modules) ∧
    (∀ key, key ∈ structuralBinderKeys document.modules →
      key ∈ binderNameKeys document.nameTable) := by
  have binderChecked : validBinderNameTableCorrespondence document = true := by
    unfold validNameTable at checked
    cases keyResult : decide (globalNameKeys document.nameTable).Nodup with
    | false => simp [keyResult] at checked
    | true =>
      cases orderResult : canonicalNameTableIdOrder document.nameTable with
      | false => simp [keyResult, orderResult] at checked
      | true =>
        cases globalResult : validGlobalNameTableCorrespondence document with
        | false => simp [keyResult, orderResult, globalResult] at checked
        | true =>
          cases binderResult : validBinderNameTableCorrespondence document with
          | false => simp [keyResult, orderResult, globalResult, binderResult] at checked
          | true => rfl
  unfold validBinderNameTableCorrespondence at binderChecked
  simp only [Bool.and_eq_true] at binderChecked
  constructor
  · exact of_decide_eq_true binderChecked.1
  constructor
  · intro key keyMember
    have keyChecked := listAllTrue_of_mem binderChecked.2.2.1 key keyMember
    exact of_decide_eq_true keyChecked
  · intro key keyMember
    have keyChecked := listAllTrue_of_mem binderChecked.2.2.2 key keyMember
    exact of_decide_eq_true keyChecked

theorem validNameTable_globalEntryCorrespondence
    {document : DecodedDocument}
    (checked : validNameTable document = true) :
    (∀ entry, entry ∈ globalNameEntries document.nameTable →
      ∃ module, module ∈ document.modules ∧
        module.moduleName = entry.moduleName ∧
        ∃ declaration, declaration ∈ module.declarations ∧
          GlobalNameEntryMatches entry module declaration) ∧
    (∀ module, module ∈ document.modules →
      ∀ declaration, declaration ∈ module.declarations →
        ∃ entry, entry ∈ document.nameTable ∧
          GlobalNameEntryMatches entry module declaration) := by
  have correspondenceChecked :
      validGlobalNameTableCorrespondence document = true := by
    unfold validNameTable at checked
    cases keyResult : decide (globalNameKeys document.nameTable).Nodup with
    | false => simp [keyResult] at checked
    | true =>
      cases orderResult : canonicalNameTableIdOrder document.nameTable with
      | false => simp [keyResult, orderResult] at checked
      | true =>
        cases relationResult : validGlobalNameTableCorrespondence document with
        | false => simp [keyResult, orderResult, relationResult] at checked
        | true => rfl
  unfold validGlobalNameTableCorrespondence at correspondenceChecked
  simp only [Bool.and_eq_true] at correspondenceChecked
  constructor
  · intro entry entryMember
    have entryChecked := listAllTrue_of_mem correspondenceChecked.1 entry entryMember
    exact globalEntryHasDeclaration_witness entryChecked
  · intro module moduleMember declaration declarationMember
    have moduleChecked :=
      listAllTrue_of_mem correspondenceChecked.2 module moduleMember
    have declarationChecked :=
      listAllTrue_of_mem moduleChecked declaration declarationMember
    exact globalEntryMatches_witness declarationChecked

theorem validNameTable_globalKeys_nodup
    {document : DecodedDocument}
    (checked : validNameTable document = true) :
    (globalNameKeys document.nameTable).Nodup := by
  have keyCheck : decide (globalNameKeys document.nameTable).Nodup = true := by
    unfold validNameTable at checked
    cases result : decide (globalNameKeys document.nameTable).Nodup with
    | false => simp [result] at checked
    | true => rfl
  exact of_decide_eq_true keyCheck

/--
For an accepted name table and an unambiguous module namespace, a source
spelling has at most one visible global declaration entry.
-/
theorem validNameTable_globalEntry_unique
    {document : DecodedDocument} {module : DecodedModule}
    {declaration : DecodedDeclaration}
    (checked : validNameTable document = true)
    (moduleMember : module ∈ document.modules)
    (declarationMember : declaration ∈ module.declarations) :
    ∃ entry, entry ∈ globalNameEntries document.nameTable ∧
      GlobalNameEntryMatches entry module declaration ∧
      ∀ other, other ∈ globalNameEntries document.nameTable →
        GlobalNameEntryMatches other module declaration → other = entry := by
  have keysNodup := validNameTable_globalKeys_nodup checked
  obtain ⟨entry, entryMember, entryMatches⟩ :=
    (validNameTable_globalEntryCorrespondence checked).2
      module moduleMember declaration declarationMember
  have entryGlobal : entry ∈ globalNameEntries document.nameTable := by
    simp [globalNameEntries, entryMember, entryMatches.1]
  refine ⟨entry, entryGlobal, entryMatches, ?_⟩
  intro other otherGlobal otherEntryMatches
  rcases entryMatches with ⟨_, entryModule, entryDeclaration, _, _⟩
  rcases otherEntryMatches with ⟨_, otherModule, otherDeclaration, _, _⟩
  have sameKey :
      (entry.moduleName, entry.declarationName) =
        (other.moduleName, other.declarationName) := by
    simp [entryModule, entryDeclaration, otherModule, otherDeclaration]
  exact nodupMap_injective keysNodup otherGlobal entryGlobal sameKey.symm

/--
Every visible global candidate originates in a real module declaration whose
module is the requester itself or one of its direct imports. Its declaration
spelling is exactly the queried source spelling.
-/
theorem visibleGlobalEntries_hasDeclarationOrigin
    {document : DecodedDocument} {module : DecodedModule}
    {spelling : String} {entry : DecodedNameEntry}
    (nameTableChecked : validNameTable document = true)
    (visible : entry ∈ visibleGlobalEntries document.nameTable module spelling) :
    ∃ owner, owner ∈ document.modules ∧
      ∃ declaration, declaration ∈ owner.declarations ∧
        GlobalNameEntryMatches entry owner declaration ∧
        (owner.moduleName = module.moduleName ∨ owner.moduleName ∈ module.imports) ∧
        (declaration.declarationName == spelling) = true := by
  have entryGlobal := visibleGlobalEntries_mem_globalNameEntries visible
  obtain ⟨owner, ownerMember, ownerName, declaration, declarationMember, entryMatches⟩ :=
    (validNameTable_globalEntryCorrespondence nameTableChecked).1 entry entryGlobal
  have visibleScope := visibleGlobalEntries_scope visible
  have ownerScope :
      owner.moduleName = module.moduleName ∨ owner.moduleName ∈ module.imports := by
    simpa [entryMatches.2.1] using visibleScope
  have visibleSpelling := visibleGlobalEntries_spelling visible
  have declarationSpelling :
      (declaration.declarationName == spelling) = true := by
    simpa [entryMatches.2.2.1] using visibleSpelling
  exact ⟨owner, ownerMember, declaration, declarationMember, entryMatches,
    ownerScope, declarationSpelling⟩

/--
Every declaration in the requesting module or one of its direct imports
contributes a visible global candidate under its exact declaration spelling.
-/
theorem moduleDeclaration_hasVisibleGlobalEntry
    {document : DecodedDocument} {module owner : DecodedModule}
    {declaration : DecodedDeclaration} {spelling : String}
    (nameTableChecked : validNameTable document = true)
    (ownerMember : owner ∈ document.modules)
    (declarationMember : declaration ∈ owner.declarations)
    (ownerVisible : owner.moduleName = module.moduleName ∨
      owner.moduleName ∈ module.imports)
    (sameSpelling : declaration.declarationName = spelling) :
    ∃ entry, entry ∈ visibleGlobalEntries document.nameTable module spelling ∧
      GlobalNameEntryMatches entry owner declaration := by
  obtain ⟨entry, entryMember, entryMatches⟩ :=
    (validNameTable_globalEntryCorrespondence nameTableChecked).2
      owner ownerMember declaration declarationMember
  have entryScope :
      entry.moduleName = module.moduleName ∨ entry.moduleName ∈ module.imports := by
    rw [entryMatches.2.1]
    exact ownerVisible
  have entrySpelling : entry.declarationName = spelling :=
    entryMatches.2.2.1.trans sameSpelling
  have filterChecked : visibleGlobalEntry module spelling entry = true := by
    simp [visibleGlobalEntry, entryMatches.1, entrySpelling, entryScope]
  exact ⟨entry, (mem_visibleGlobalEntries_iff.mpr ⟨entryMember, filterChecked⟩),
    entryMatches⟩


theorem visibleGlobalEntries_atMostOne
    {document : DecodedDocument} {module : DecodedModule} {spelling : String}
    (nameTableChecked : validNameTable document = true)
    (namespaceChecked : validVisibleNamespace document.nameTable module = true)
    {left right : DecodedNameEntry}
    (leftMember : left ∈ visibleGlobalEntries document.nameTable module spelling)
    (rightMember : right ∈ visibleGlobalEntries document.nameTable module spelling) :
    left = right := by
  have globalKeysNodup := validNameTable_globalKeys_nodup nameTableChecked
  have leftSpelling : left.declarationName = spelling := by
    have h := visibleGlobalEntries_spelling leftMember
    simpa using h
  have rightSpelling : right.declarationName = spelling := by
    have h := visibleGlobalEntries_spelling rightMember
    simpa using h
  have leftScope :
      left.moduleName = module.moduleName ∨ left.moduleName ∈ module.imports := by
    exact visibleGlobalEntries_scope leftMember
  have rightScope :
      right.moduleName = module.moduleName ∨ right.moduleName ∈ module.imports := by
    exact visibleGlobalEntries_scope rightMember
  by_cases sameModule : left.moduleName = right.moduleName
  · have leftGlobalEntry := visibleGlobalEntries_mem_globalNameEntries leftMember
    have rightGlobalEntry := visibleGlobalEntries_mem_globalNameEntries rightMember
    have sameKey :
        (left.moduleName, left.declarationName) =
          (right.moduleName, right.declarationName) := by
      simp [sameModule, leftSpelling, rightSpelling]
    exact nodupMap_injective globalKeysNodup leftGlobalEntry rightGlobalEntry sameKey
  · rcases leftScope with leftLocal | leftImported
    · rcases rightScope with rightLocal | rightImported
      · exact False.elim (sameModule (leftLocal.trans rightLocal.symm))
      · have localName := visibleGlobalEntries_localName_mem leftMember leftLocal
        have importedName := visibleGlobalEntries_importedName_mem rightMember rightImported
        have localSpelling :
            spelling ∈ localGlobalNames document.nameTable module := by
          simpa [leftSpelling] using localName
        have importedSpelling :
            spelling ∈ importedGlobalNames document.nameTable module := by
          simpa [rightSpelling] using importedName
        exact False.elim
          ((validVisibleNamespace_localNames_disjoint
            document.nameTable module namespaceChecked) spelling localSpelling importedSpelling)
    · rcases rightScope with rightLocal | rightImported
      · have localName := visibleGlobalEntries_localName_mem rightMember rightLocal
        have importedName := visibleGlobalEntries_importedName_mem leftMember leftImported
        have localSpelling :
            spelling ∈ localGlobalNames document.nameTable module := by
          simpa [rightSpelling] using localName
        have importedSpelling :
            spelling ∈ importedGlobalNames document.nameTable module := by
          simpa [leftSpelling] using importedName
        exact False.elim
          ((validVisibleNamespace_localNames_disjoint
            document.nameTable module namespaceChecked) spelling localSpelling importedSpelling)
      · have importedNodup :=
          validVisibleNamespace_importedNames_nodup
            document.nameTable module namespaceChecked
        have leftImportedEntry :=
          visibleGlobalEntries_mem_importedGlobalEntries leftMember leftImported
        have rightImportedEntry :=
          visibleGlobalEntries_mem_importedGlobalEntries rightMember rightImported
        have sameName : left.declarationName = right.declarationName :=
          leftSpelling.trans rightSpelling.symm
        exact nodupMap_injective importedNodup leftImportedEntry rightImportedEntry sameName

private def sameDeclarationRecord
    (left right : DecodedDeclaration) : Bool :=
  decide (left.source = right.source) &&
  left.declarationName == right.declarationName &&
  left.kind == right.kind &&
  left.valueJson.compress == right.valueJson.compress

private def validModuleRecordsBody (document : DecodedDocument) : Bool := Id.run do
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
    if !(checkResolverOrderCertificate module.externalNames
        (module.declarations.map fun declaration => declaration.source)
        module.certificate) then return false
  return true

/--
All external IDs in a valid module record are exactly the canonical global-ID
projection of that module's direct imports. This is a sequence equality, so it
also fixes the grouping and order: imported module path first, declaration
spelling second.
-/
def validModuleRecords (document : DecodedDocument) : Bool :=
  (document.modules.all (moduleExternalNamesMatch document.nameTable)) &&
    validModuleRecordsBody document

theorem validModuleRecords_directImportProjection
    {document : DecodedDocument}
    (checked : validModuleRecords document = true) :
    ∀ module, module ∈ document.modules →
      module.externalNames = expectedDirectImportIds document.nameTable module.imports := by
  have allChecked :
      document.modules.all (moduleExternalNamesMatch document.nameTable) = true := by
    unfold validModuleRecords at checked
    cases result : document.modules.all (moduleExternalNamesMatch document.nameTable) with
    | false => simp [result] at checked
    | true => rfl
  intro module member
  have moduleChecked := listAllTrue_of_mem allChecked module member
  unfold moduleExternalNamesMatch at moduleChecked
  exact of_decide_eq_true moduleChecked



/--
Build the direct-index table from canonical global IDs to their declared
source types. Accepted name tables place every global ID in this initial
contiguous range.
-/
private def globalDeclarationTypeTable (document : DecodedDocument) :
    Array (Option SourceType) := Id.run do
  let mut types : Array (Option SourceType) :=
    Array.replicate (globalNameCount document.nameTable) none
  for module in document.modules do
    for declaration in module.declarations do
      if declaration.source.name < types.size then
        types := types.set! declaration.source.name (some declaration.source.type)
  return types

/--
Construct the type environment containing exactly this module's validated
direct-import IDs. Both visibility and type lookup use bounded array access.
-/
def moduleExternalContext
    (document : DecodedDocument) (module : DecodedModule) : SourceContext := Id.run do
  let globalTypes := globalDeclarationTypeTable document
  let mut visible : Array Bool := Array.replicate globalTypes.size false
  for identifier in module.externalNames do
    if identifier < visible.size then
      visible := visible.set! identifier true
  return fun identifier =>
    match visible[identifier]?, globalTypes[identifier]? with
    | some true, some (some sourceType) => some sourceType
    | _, _ => none

/-- Check every module's ordered declaration initializers against source types. -/
def validModuleDeclarationTyping (document : DecodedDocument) : Bool :=
  document.modules.all fun module =>
    checkSourceDeclarationsTyped
      (moduleExternalContext document module)
      (module.orderedDeclarations.map fun declaration => declaration.source)

/-- Proof-carrying result for every module's certified declaration sequence. -/
structure ValidatedModuleTyping (document : DecodedDocument) : Prop where
  declarationsTyped :
    ∀ module, module ∈ document.modules →
      SourceDeclarationsTyped
        (moduleExternalContext document module)
        (module.orderedDeclarations.map fun declaration => declaration.source)

/-- A successful module check constructs its complete typing evidence. -/
theorem validModuleDeclarationTyping_sound
    {document : DecodedDocument}
    (checked : validModuleDeclarationTyping document = true) :
    ValidatedModuleTyping document := by
  constructor
  intro module member
  have allChecked :
      document.modules.all (fun candidate =>
        checkSourceDeclarationsTyped
          (moduleExternalContext document candidate)
          (candidate.orderedDeclarations.map fun declaration => declaration.source)) = true := by
    simpa [validModuleDeclarationTyping] using checked
  have moduleChecked := listAllTrue_of_mem allChecked module member
  exact checkSourceDeclarationsTyped_sound moduleChecked

/-- A typed decode returns both the original document and its Lean typing proof. -/
structure TypedDecodedDocument where
  document : DecodedDocument
  occurrenceEvidence : ValidatedVariableOccurrences document
  typing : ValidatedModuleTyping document

/--
Decode a certificate and retain the exact path/ID equality between the raw
JSON name-resolution traversal and the independently decoded SourceExpr tree.
-/
def decodeResolverOrderDocumentWithEvidence (raw : String) :
    Except String (Σ document : DecodedDocument, ValidatedVariableOccurrences document) := do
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
  let evidence ← validateSourceNameResolution document
  pure ⟨document, evidence⟩


/--
Decode a v2 resolver certificate and additionally verify the source type of
every declaration initializer in certified dependency order. The v2 format
does not carry the root run expression, so this is declaration typing rather
than a complete source-program typing certificate.
-/
def decodeTypedResolverOrderDocumentWithEvidence (raw : String) :
    Except String TypedDecodedDocument := do
  let ⟨document, occurrenceEvidence⟩ ← decodeResolverOrderDocumentWithEvidence raw
  if checked : validModuleDeclarationTyping document = true then
    pure ⟨document, occurrenceEvidence, validModuleDeclarationTyping_sound checked⟩
  else
    throw "resolver certificate declaration typing is inconsistent"

/-- Return the document and its resolver-checked variable occurrence records. -/
def decodeResolverOrderDocumentWithOccurrences (raw : String) :
    Except String (DecodedDocument × List ResolvedVariableOccurrence) := do
  let ⟨document, evidence⟩ ← decodeResolverOrderDocumentWithEvidence raw
  pure (document, evidence.occurrences)

/-- Backward-compatible decoder that discards the optional occurrence evidence. -/
def decodeResolverOrderDocument (raw : String) : Except String DecodedDocument := do
  let (document, _occurrences) ← decodeResolverOrderDocumentWithOccurrences raw
  pure document



/-- Structural binder keys projected independently from a decoded source expression. -/
def sourceExpressionBinderKeys (path : List String) :
    SourceExpr → List (List String × CertName)
  | .rational _ => []
  | .boolean _ => []
  | .variable _ => []
  | .add left right =>
      sourceExpressionBinderKeys (path ++ ["left"]) left ++
      sourceExpressionBinderKeys (path ++ ["right"]) right
  | .multiply left right =>
      sourceExpressionBinderKeys (path ++ ["left"]) left ++
      sourceExpressionBinderKeys (path ++ ["right"]) right
  | .equal left right =>
      sourceExpressionBinderKeys (path ++ ["left"]) left ++
      sourceExpressionBinderKeys (path ++ ["right"]) right
  | .apply fn arg =>
      sourceExpressionBinderKeys (path ++ ["function"]) fn ++
      sourceExpressionBinderKeys (path ++ ["argument"]) arg
  | .lambda parameter _ body =>
      (path ++ ["lambda_parameter"], parameter) ::
        sourceExpressionBinderKeys (path ++ ["lambda_body"]) body
  | .letIn name _ value body =>
      (path ++ ["let_name"], name) ::
        (sourceExpressionBinderKeys (path ++ ["let_value"]) value ++
          sourceExpressionBinderKeys (path ++ ["let_body"]) body)

/-- Lexicographic ordering for the run-local binder path/ID projection. -/
private def binderKeyBefore
    (left right : List String × CertName) : Bool :=
  lexLessStrings left.1 right.1

private def insertBinderKey
    (entry : List String × CertName) :
    List (List String × CertName) → List (List String × CertName)
  | [] => [entry]
  | head :: tail =>
      if binderKeyBefore entry head then entry :: head :: tail
      else head :: insertBinderKey entry tail

/-- Sort structural binder keys by the same path order as the v2 name table. -/
def sortSourceBinderKeys
    (entries : List (List String × CertName)) :
    List (List String × CertName) :=
  entries.foldl (fun sorted entry => insertBinderKey entry sorted) []

/--
The type environment at the root run site contains all declarations of the
root module, plus only its already validated direct-import declarations.
-/
def rootProgramContext
    (document : DecodedDocument) (root : DecodedModule) : SourceContext :=
  extendSourceDeclarations
    (moduleExternalContext document root)
    (root.orderedDeclarations.map fun declaration => declaration.source)

/-- Empty source environment used before the first certified module. -/
def emptySourceContext : SourceContext := fun _ => none

/-- All reachable declarations in canonical module and dependency order. -/
def decodedProgramDeclarations (document : DecodedDocument) :
    List SourceDeclaration :=
  document.modules.flatMap fun module =>
    module.orderedDeclarations.map fun declaration => declaration.source

/-- The global environment after the complete flattened declaration sequence. -/
def decodedProgramContext (document : DecodedDocument) : SourceContext :=
  extendSourceDeclarations emptySourceContext (decodedProgramDeclarations document)

/-- Complete source-program evidence, including the previously omitted root run. -/
structure TypedDecodedSourceProgram where
  typedDeclarations : TypedDecodedDocument
  rootModule : DecodedModule
  rootRun : SourceExpr
  rootRunType : SourceType
  runBinderEntries : List DecodedNameEntry
  runBinderPathIdCorrespondence :
    sortSourceBinderKeys
        (runBinderEntries.map fun entry => (entry.binderPath, entry.id)) =
      sortSourceBinderKeys (sourceExpressionBinderKeys [] rootRun)
  runOccurrences : List ResolvedVariableOccurrence
  runOccurrencePathIdCorrespondence :
    resolvedVariableOccurrenceKeys runOccurrences =
      (sourceExpressionVariableKeys [] rootRun).map fun item =>
        (rootModule.moduleName, "$run", item.1, item.2)
  rootDeclarationsTyping :
    SourceDeclarationsTyped
      (moduleExternalContext typedDeclarations.document rootModule)
      (rootModule.orderedDeclarations.map fun declaration => declaration.source)
  runTyping :
    InferredSourceTyping
      (rootProgramContext typedDeclarations.document rootModule) rootRun
  runTypingMatchesAnnotation : runTyping.inferredType = rootRunType
  allDeclarationsTyping :
    SourceDeclarationsTyped emptySourceContext
      (decodedProgramDeclarations typedDeclarations.document)
  wholeProgramRunTyping :
    InferredSourceTyping
      (decodedProgramContext typedDeclarations.document) rootRun
  wholeProgramRunTypingMatchesAnnotation :
    wholeProgramRunTyping.inferredType = rootRunType
  loweredProgramTyping :
    CoreHasType (lowerContext emptySourceContext)
      (lower (lowerDeclarations
        (decodedProgramDeclarations typedDeclarations.document) rootRun))
      (lowerType rootRunType)

/--
Decode a separately versioned source-program certificate. The embedded
resolver v2 document is checked by its existing decoder; the envelope adds
the root run expression, canonical run-local binders, and its inferred type.
-/
def decodeSourceProgramCertificateWithEvidence (raw : String) :
    Except String TypedDecodedSourceProgram := do
  let json ← parseCanonicalJson raw
  exactObjectKeys json
    ["version", "program_encoding", "resolver_certificate",
      "root_run", "root_run_type", "run_binders"]
  if (← natField json "version") != 1 then
    throw "unsupported source-program certificate version"
  if (← stringField json "program_encoding") !=
      "source-program-v1-with-root-run" then
    throw "unsupported source-program encoding"

  let resolverJson ← field json "resolver_certificate"
  let typedDeclarations ←
    decodeTypedResolverOrderDocumentWithEvidence resolverJson.compress
  let document := typedDeclarations.document

  let rootOption := moduleByName document.modules document.rootModule
  let root ←
    match rootOption with
    | some root => pure root
    | none => throw "source-program root module is missing"
  if !(root.moduleName == document.rootModule) then
    throw "source-program root module lookup is inconsistent"

  let rootRunJson ← field json "root_run"
  let rootRun ← decodeSourceExpr 128 rootRunJson
  let rootRunType ← decodeSourceType 32 (← field json "root_run_type")
  let runBinderEntries ←
    decodeArray decodeNameEntry (← field json "run_binders")

  if document.nameTable.length + runBinderEntries.length > maxNameEntries then
    throw "source-program name table exceeds its size limit"

  if !(runBinderEntries.all fun entry =>
      entry.kind == "binder" &&
      entry.moduleName == document.rootModule &&
      entry.declarationName == "$run" &&
      validSourceIdentifier entry.spelling &&
      !entry.binderPath.isEmpty) then
    throw "run-local binder entry has an invalid owner, kind, path, or spelling"

  let expectedRunBinderIds :=
    (List.range runBinderEntries.length).map
      (fun offset => document.nameTable.length + offset)
  if runBinderEntries.map (fun entry => entry.id) != expectedRunBinderIds then
    throw "run-local binder IDs are not the canonical contiguous suffix"

  let suppliedBinderKeys := sortSourceBinderKeys
    (runBinderEntries.map fun entry => (entry.binderPath, entry.id))
  let decodedBinderKeys := sortSourceBinderKeys
    (sourceExpressionBinderKeys [] rootRun)
  if binderCorrespondence : suppliedBinderKeys = decodedBinderKeys then
    let entriesById := (document.nameTable ++ runBinderEntries).toArray
    let runOccurrences ← validateResolvedExpressionNames
      document.nameTable entriesById root "$run" [] [] rootRunJson
    let expectedOccurrenceKeys :=
      (sourceExpressionVariableKeys [] rootRun).map fun item =>
        (root.moduleName, "$run", item.1, item.2)
    let actualOccurrenceKeys := resolvedVariableOccurrenceKeys runOccurrences
    if occurrenceCorrespondence : actualOccurrenceKeys = expectedOccurrenceKeys then
      let typingOption := inferSourceTypeWithEvidence
        (rootProgramContext document root) rootRun
      let runTyping ←
        match typingOption with
        | some typing => pure typing
        | none =>
            throw "root run expression is not well-typed in its certified module context"
      let rootDeclarations :=
        root.orderedDeclarations.map fun declaration => declaration.source
      if declarationsChecked : checkSourceDeclarationsTyped
          (moduleExternalContext document root) rootDeclarations = true then
        let declarationsTyping := checkSourceDeclarationsTyped_sound declarationsChecked
        if typeMatches : runTyping.inferredType = rootRunType then
          let programDeclarations := decodedProgramDeclarations document
          if allDeclarationsChecked : checkSourceDeclarationsTyped
              emptySourceContext programDeclarations = true then
            let allDeclarationsTyping :=
              checkSourceDeclarationsTyped_sound allDeclarationsChecked
            let programTypingOption := inferSourceTypeWithEvidence
              (decodedProgramContext document) rootRun
            let programTyping ←
              match programTypingOption with
              | some typing => pure typing
              | none =>
                  throw "root run is not well-typed in the flattened module-declaration context"
            if programTypeMatches : programTyping.inferredType = rootRunType then
              let loweredTyping : CoreHasType
                  (lowerContext emptySourceContext)
                  (lower (lowerDeclarations programDeclarations rootRun))
                  (lowerType rootRunType) := by
                rw [← programTypeMatches]
                exact lower_typed_program_preserves_typing
                  allDeclarationsTyping programTyping.derivation
              pure {
                typedDeclarations := typedDeclarations
                rootModule := root
                rootRun := rootRun
                rootRunType := rootRunType
                runBinderEntries := runBinderEntries
                runBinderPathIdCorrespondence := binderCorrespondence
                runOccurrences := runOccurrences
                runOccurrencePathIdCorrespondence := occurrenceCorrespondence
                rootDeclarationsTyping := declarationsTyping
                runTyping := runTyping
                runTypingMatchesAnnotation := typeMatches
                allDeclarationsTyping := allDeclarationsTyping
                wholeProgramRunTyping := programTyping
                wholeProgramRunTypingMatchesAnnotation := programTypeMatches
                loweredProgramTyping := loweredTyping
              }
            else
              throw "flattened source-program inference disagrees with the root-run type annotation"
          else
            throw "flattened reachable-module declarations are not dependency-ordered and well-typed"
        else
          throw "root run inferred type does not match the certificate annotation"
      else
        throw "root module declarations failed the dependency-ordered typing check"
    else
      throw "JSON root-run variable occurrences do not match decoded source-expression paths and IDs"
  else
    throw "run-local binder paths and IDs do not match the decoded root-run expression"

end ResolverCertificateJson
end Arithion
