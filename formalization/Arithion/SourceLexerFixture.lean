import Lean
import Arithion.SourceLexing

open Lean
open Arithion.SourceLexing

private def jsonField (json : Json) (key : String) : Except String Json :=
  json.getObjVal? key

private def stringField (json : Json) (key : String) : Except String String := do
  (← jsonField json key).getStr?

private def natField (json : Json) (key : String) : Except String Nat := do
  (← jsonField json key).getNat?

private def decodeArray {α : Type} (decode : Json → Except String α)
    (json : Json) : Except String (List α) := do
  let values ← json.getArr?
  values.toList.mapM decode

private def decodeSpan (sourceName : String) (json : Json) :
    Except String SourceLexSpan := do
  pure {
    sourceName := sourceName
    startOffset := (← natField json "start")
    endOffset := (← natField json "end")
    startLine := (← natField json "line")
    startColumn := (← natField json "column")
    endLine := (← natField json "end_line")
    endColumn := (← natField json "end_column")
  }

private def decodeToken (sourceName : String) (json : Json) :
    Except String SourceToken := do
  let kindName ← stringField json "kind"
  let kind ←
    match kindName with
    | "IDENT" => pure SourceTokenKind.identifier
    | "NUMBER" => pure SourceTokenKind.number
    | "SYMBOL" => pure SourceTokenKind.symbol
    | "EOF" => pure SourceTokenKind.eof
    | _ => throw s!"unknown fixture token kind: {kindName}"
  let value ← stringField json "value"
  let span ← decodeSpan sourceName (← jsonField json "span")
  pure { kind := kind, value := value, span := span }

private def checkCase (caseJson : Json) : Except String Unit := do
  let name ← stringField caseJson "name"
  let source ← stringField caseJson "source"
  let actual := lexSource source name
  match caseJson.getObjVal? "error" with
  | .ok errorJson =>
      let code ← stringField errorJson "code"
      if code != "E_UNEXPECTED_CHARACTER" then
        throw s!"{name}: unsupported expected lexer error {code}"
      let expectedSpan ← decodeSpan name (← jsonField errorJson "span")
      let expectedCodepoint ← natField errorJson "codepoint"
      match actual with
      | .error (.unexpectedCharacter span codepoint) =>
          if span != expectedSpan then
            throw s!"{name}: unexpected-character source span differs"
          if codepoint != expectedCodepoint then
            throw s!"{name}: unexpected-character code point differs"
      | .error error =>
          throw s!"{name}: lexer returned a different error: {repr error}"
      | .ok _ =>
          throw s!"{name}: reference lexer accepted a Python-rejected input"
  | .error _ =>
      let expectedTokens ←
        decodeArray (decodeToken name) (← jsonField caseJson "tokens")
      match actual with
      | .ok actualTokens =>
          if actualTokens != expectedTokens then
            throw s!"{name}: token kinds, values, offsets, or line/column spans differ"
      | .error error =>
          throw s!"{name}: reference lexer rejected a Python-accepted input: {repr error}"

def main (args : List String) : IO Unit := do
  let some fixturePath := args.head? |
    throw <| IO.userError "expected a generated source lexer fixture path"
  let raw ← IO.FS.readFile fixturePath
  let json ←
    match Json.parse raw with
    | .ok value => pure value
    | .error error => throw <| IO.userError s!"invalid lexer fixture JSON: {error}"
  let version ←
    match natField json "version" with
    | .ok value => pure value
    | .error error => throw <| IO.userError error
  if version != 1 then
    throw <| IO.userError "unsupported source lexer fixture version"
  let casesJson ←
    match jsonField json "cases" with
    | .ok value => pure value
    | .error error => throw <| IO.userError error
  let cases ←
    match casesJson.getArr? with
    | .ok values => pure values
    | .error error => throw <| IO.userError error
  for caseJson in cases do
    match checkCase caseJson with
    | .ok _ => pure ()
    | .error error => throw <| IO.userError error
  IO.println s!"source lexer reference accepted {cases.size} Python-generated conformance cases"
