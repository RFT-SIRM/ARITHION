import Lean

namespace Arithion
namespace SourceLexing

/-- Token classes emitted by the v0.1 source lexer. Keywords remain identifiers. -/
inductive SourceTokenKind where
  | identifier
  | number
  | symbol
  | eof
  deriving Repr, BEq, DecidableEq

/-- Offsets and columns count Unicode scalar values, not UTF-8 bytes or display cells. -/
structure SourceLexSpan where
  sourceName : String
  startOffset : Nat
  endOffset : Nat
  startLine : Nat
  startColumn : Nat
  endLine : Nat
  endColumn : Nat
  deriving Repr, BEq, DecidableEq

/-- One token and its half-open source span. -/
structure SourceToken where
  kind : SourceTokenKind
  value : String
  span : SourceLexSpan
  deriving Repr, BEq, DecidableEq

/-- Lexical failures that are observable in the bounded v0.1 lexer. -/
inductive SourceLexError where
  | sourceTooLarge (span : SourceLexSpan)
  | tokenLimit
  | unexpectedCharacter (span : SourceLexSpan) (codepoint : Nat)
  | fuelExhausted
  deriving Repr, BEq, DecidableEq

/--
Python 3.13 `str.isspace()` code points used by the executable lexer.
The list is explicit so the reference model does not inherit the host runtime's
Unicode database version implicitly.
-/
def python313WhitespaceCodepoints : List Nat :=
  [9, 10, 11, 12, 13, 28, 29, 30, 31, 32, 133, 160, 5760,
   8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202,
   8232, 8233, 8239, 8287, 12288]

/-- Exact whitespace predicate used by the Python 3.13 frontend contract. -/
def isSourceWhitespace (character : Char) : Bool :=
  python313WhitespaceCodepoints.contains character.toNat

/-- ASCII decimal digit predicate. -/
def isAsciiDigit (character : Char) : Bool :=
  let codepoint := character.toNat
  decide (48 ≤ codepoint ∧ codepoint ≤ 57)

/-- ASCII letter predicate. -/
def isAsciiLetter (character : Char) : Bool :=
  let codepoint := character.toNat
  decide ((65 ≤ codepoint ∧ codepoint ≤ 90) ∨
    (97 ≤ codepoint ∧ codepoint ≤ 122))

/-- ASCII identifier continuation predicate. -/
def isIdentifierContinuation (character : Char) : Bool :=
  isAsciiLetter character || isAsciiDigit character || character == '_'

/-- Consume the longest prefix satisfying a character predicate. -/
def takeWhileChars (predicate : Char → Bool) :
    List Char → List Char × List Char
  | [] => ([], [])
  | character :: rest =>
      if predicate character then
        let (taken, remaining) := takeWhileChars predicate rest
        (character :: taken, remaining)
      else
        ([], character :: rest)

/--
Advance a one-based line/column pair. Only LF starts a new line, matching the
Python source-span index: CR, tabs, Unicode separators, and other whitespace
advance the column by one code point.
-/
def advancePosition (characters : List Char) (position : Nat × Nat) :
    Nat × Nat :=
  characters.foldl
    (fun current character =>
      if character == '\n' then (current.1 + 1, 1)
      else (current.1, current.2 + 1))
    position

private def makeSpan (sourceName : String) (startOffset : Nat)
    (startLine startColumn : Nat) (characters : List Char) : SourceLexSpan :=
  let (endLine, endColumn) := advancePosition characters (startLine, startColumn)
  {
    sourceName := sourceName
    startOffset := startOffset
    endOffset := startOffset + characters.length
    startLine := startLine
    startColumn := startColumn
    endLine := endLine
    endColumn := endColumn
  }

private def makeToken (sourceName : String) (kind : SourceTokenKind)
    (characters : List Char) (offset line column : Nat) : SourceToken :=
  {
    kind := kind
    value := String.ofList characters
    span := makeSpan sourceName offset line column characters
  }

/--
Scan a contiguous rational literal. The slash and denominator are included
only when the slash is immediately followed by an ASCII digit.
-/
def scanNumber (input : List Char) : List Char × List Char :=
  let (numerator, afterNumerator) := takeWhileChars isAsciiDigit input
  match afterNumerator with
  | '/' :: firstDenominatorDigit :: rest =>
      if isAsciiDigit firstDenominatorDigit then
        let (denominator, remaining) :=
          takeWhileChars isAsciiDigit (firstDenominatorDigit :: rest)
        (numerator ++ ('/' :: denominator), remaining)
      else
        (numerator, afterNumerator)
  | _ => (numerator, afterNumerator)

/-- One-character punctuation/operator symbols from the v0.1 grammar. -/
def isSingleSymbol (character : Char) : Bool :=
  [';', '.', ',', ':', '(', ')', '=', '+', '*', '-'].contains character

/--
Fuel-bounded reference scanner. Fuel decreases once for every consumed source
character or comment, and the token budget counts EOF exactly as Python does.
-/
private def scanTokens :
    Nat → Nat → String → List Char → Nat → Nat → Nat → List SourceToken →
      Except SourceLexError (List SourceToken)
  | 0, _, _, _, _, _, _, _ => .error .fuelExhausted
  | Nat.succ fuel, budget, sourceName, [], offset, line, column, reversedTokens =>
      if budget == 0 then
        .error .tokenLimit
      else
        let eofSpan : SourceLexSpan := {
          sourceName := sourceName
          startOffset := offset
          endOffset := offset
          startLine := line
          startColumn := column
          endLine := line
          endColumn := column
        }
        let eofToken : SourceToken := {
          kind := .eof
          value := ""
          span := eofSpan
        }
        .ok (reversedTokens.reverse ++ [eofToken])
  | Nat.succ fuel, budget, sourceName, character :: rest,
      offset, line, column, reversedTokens =>
      if isSourceWhitespace character then
        let (nextLine, nextColumn) :=
          advancePosition [character] (line, column)
        scanTokens fuel budget sourceName rest (offset + 1)
          nextLine nextColumn reversedTokens
      else if character == '#' then
        let (commentBody, afterComment) :=
          takeWhileChars (fun current => current != '\n') rest
        let (lineFeed, remaining) :=
          match afterComment with
          | '\n' :: tail => (['\n'], tail)
          | _ => ([], [])
        let consumed := ['#'] ++ commentBody ++ lineFeed
        let (nextLine, nextColumn) :=
          advancePosition consumed (line, column)
        scanTokens fuel budget sourceName remaining
          (offset + consumed.length) nextLine nextColumn reversedTokens
      else
        let candidate : Option (SourceTokenKind × List Char × List Char) :=
          match character :: rest with
          | '-' :: '>' :: tail => some (.symbol, ['-', '>'], tail)
          | '=' :: '>' :: tail => some (.symbol, ['=', '>'], tail)
          | '=' :: '=' :: tail => some (.symbol, ['=', '='], tail)
          | _ =>
              if isAsciiDigit character then
                let (token, remaining) := scanNumber (character :: rest)
                some (.number, token, remaining)
              else if isAsciiLetter character || character == '_' then
                let (token, remaining) :=
                  takeWhileChars isIdentifierContinuation (character :: rest)
                some (.identifier, token, remaining)
              else if isSingleSymbol character then
                some (.symbol, [character], rest)
              else
                none
        match candidate with
        | none =>
            let span := makeSpan sourceName offset line column [character]
            .error (.unexpectedCharacter span character.toNat)
        | some (kind, tokenCharacters, remaining) =>
            if budget == 0 then
              .error .tokenLimit
            else
              let token := makeToken sourceName kind tokenCharacters offset line column
              let (nextLine, nextColumn) :=
                advancePosition tokenCharacters (line, column)
              scanTokens fuel (budget - 1) sourceName remaining
                (offset + tokenCharacters.length) nextLine nextColumn
                (token :: reversedTokens)

/--
Tokenize one source string according to the bounded Arithion v0.1 lexical
contract. Offsets and columns count Unicode code points; line numbers advance
only at LF. The final EOF token consumes one unit of the token budget.
-/
def lexSource (text : String) (sourceName : String := "<source>") :
    Except SourceLexError (List SourceToken) :=
  let characters := text.toList
  if characters.length > 1_000_000 then
    let (endLine, endColumn) := advancePosition characters (1, 1)
    let span : SourceLexSpan := {
      sourceName := sourceName
      startOffset := 0
      endOffset := characters.length
      startLine := 1
      startColumn := 1
      endLine := endLine
      endColumn := endColumn
    }
    .error (.sourceTooLarge span)
  else
    scanTokens (characters.length + 1) 100_000 sourceName characters
      0 1 1 []

end SourceLexing
end Arithion
