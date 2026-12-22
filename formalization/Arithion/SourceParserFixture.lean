import Lean
import Arithion.SourceParsing

open Lean
open Arithion.SourceParsing

private def jsonField (json : Json) (key : String) : Except String Json :=
  json.getObjVal? key

private def stringField (json : Json) (key : String) : Except String String := do
  (← jsonField json key).getStr?

private def arrayField (json : Json) (key : String) : Except String (Array Json) := do
  (← jsonField json key).getArr?

private def natField (json : Json) (key : String) : Except String Nat := do
  (← jsonField json key).getNat?

private def hasField (json : Json) (key : String) : Bool :=
  match json.getObjVal? key with
  | .ok _ => true
  | .error _ => false

private def checkExpectedError (name : String) (caseJson : Json)
    (actual : SourceParserError) : Except String Unit := do
  let errorJson ← jsonField caseJson "error"
  let expectedCode ← stringField errorJson "code"
  let expectedSpan ← jsonField errorJson "span"
  if actual.code != expectedCode then
    throw s!"{name}: parser error code differs; expected {expectedCode}, got {actual.code}"
  if spanToJson actual.span != expectedSpan then
    throw s!"{name}: parser error source span differs"

private def checkExpressionCase (caseJson : Json) : Except String Unit := do
  let name ← stringField caseJson "name"
  let source ← stringField caseJson "source"
  let expectedError := hasField caseJson "error"
  match parseExpressionSource source (name ++ ".expr") with
  | .ok expression =>
      if expectedError then
        throw s!"{name}: Lean parser accepted a Python-rejected expression"
      let expected ← jsonField caseJson "ast"
      if parsedExprToJson expression != expected then
        throw s!"{name}: parsed expression AST or source spans differ"
  | .error error =>
      if !expectedError then
        throw s!"{name}: Lean parser rejected a Python-accepted expression with {error.code}"
      checkExpectedError name caseJson error

private def checkTypeCase (caseJson : Json) : Except String Unit := do
  let name ← stringField caseJson "name"
  let source ← stringField caseJson "source"
  let expectedError := hasField caseJson "error"
  match parseTypeSource source (name ++ ".type") with
  | .ok sourceType =>
      if expectedError then
        throw s!"{name}: Lean parser accepted a Python-rejected type"
      let expected ← jsonField caseJson "type"
      if sourceTypeToJson sourceType != expected then
        throw s!"{name}: parsed source type differs"
  | .error error =>
      if !expectedError then
        throw s!"{name}: Lean parser rejected a Python-accepted type with {error.code}"
      checkExpectedError name caseJson error

def main (args : List String) : IO Unit := do
  let some fixturePath := args.head? |
    throw <| IO.userError "expected a generated source parser fixture path"
  let raw ← IO.FS.readFile fixturePath
  let json ←
    match Json.parse raw with
    | .ok value => pure value
    | .error error => throw <| IO.userError s!"invalid source parser fixture JSON: {error}"
  let version ←
    match natField json "version" with
    | .ok value => pure value
    | .error error => throw <| IO.userError s!"invalid source parser fixture version: {error}"
  if version != 1 then
    throw <| IO.userError "unsupported source parser fixture version"
  let expressions ←
    match arrayField json "expressions" with
    | .ok values => pure values
    | .error error => throw <| IO.userError error
  let types ←
    match arrayField json "types" with
    | .ok values => pure values
    | .error error => throw <| IO.userError error
  for expressionCase in expressions do
    match checkExpressionCase expressionCase with
    | .ok _ => pure ()
    | .error error => throw <| IO.userError error
  for typeCase in types do
    match checkTypeCase typeCase with
    | .ok _ => pure ()
    | .error error => throw <| IO.userError error
  IO.println s!"Lean source parser matched {expressions.size} Python expression cases and {types.size} Python type cases"
