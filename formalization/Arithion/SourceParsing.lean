import Lean
import Arithion.SourceLexing
import Arithion.SourcePreservation

namespace Arithion
namespace SourceParsing

open SourceLexing
open SourcePreservation
open Lean

/-- Source expression AST before name resolution; original spellings and spans remain intact. -/
inductive ParsedExpr where
  | number : Rat → SourceLexSpan → ParsedExpr
  | boolean : Bool → SourceLexSpan → ParsedExpr
  | name : String → SourceLexSpan → ParsedExpr
  | binary : String → ParsedExpr → ParsedExpr → SourceLexSpan → ParsedExpr
  | call : ParsedExpr → ParsedExpr → SourceLexSpan → ParsedExpr
  | lambda : String → SourceType → ParsedExpr → SourceLexSpan → ParsedExpr
  | localLet : String → SourceType → ParsedExpr → ParsedExpr → SourceLexSpan → ParsedExpr
  deriving Repr, DecidableEq

/-- Parser diagnostics retain the stable code and primary source span. -/
structure SourceParserError where
  code : String
  span : SourceLexSpan
  previousSpan : Option SourceLexSpan := none
  deriving Repr, BEq, DecidableEq

private def emptySpan (sourceName : String) : SourceLexSpan :=
  {
    sourceName := sourceName
    startOffset := 0
    endOffset := 0
    startLine := 1
    startColumn := 1
    endLine := 1
    endColumn := 1
  }

private def currentSpan (tokens : List SourceToken) : SourceLexSpan :=
  match tokens with
  | token :: _ => token.span
  | [] => emptySpan "<parser>"

private def parserError (code : String) (span : SourceLexSpan) : SourceParserError :=
  { code := code, span := span }

private def coverSpan (first last : SourceLexSpan) : SourceLexSpan :=
  {
    first with
    endOffset := last.endOffset
    endLine := last.endLine
    endColumn := last.endColumn
  }

private def reservedWords : List String :=
  ["module", "import", "let", "fn", "run", "lambda", "in", "true", "false"]

/-- Consume one exact punctuation token. -/
def expectSymbol (tokens : List SourceToken) (value : String) :
    Except SourceParserError (SourceToken × List SourceToken) := do
  let some token := tokens.head? |
    throw (parserError "E_EXPECTED_SYMBOL" (currentSpan tokens))
  if token.kind == .symbol && token.value == value then
    match tokens with
    | _ :: rest => pure (token, rest)
    | [] => throw (parserError "E_EXPECTED_SYMBOL" token.span)
  else
    throw (parserError "E_EXPECTED_SYMBOL" token.span)

/-- Consume one exact reserved word. -/
def expectKeyword (tokens : List SourceToken) (value : String) :
    Except SourceParserError (SourceToken × List SourceToken) := do
  let some token := tokens.head? |
    throw (parserError "E_EXPECTED_KEYWORD" (currentSpan tokens))
  if token.kind == .identifier && token.value == value then
    match tokens with
    | _ :: rest => pure (token, rest)
    | [] => throw (parserError "E_EXPECTED_KEYWORD" token.span)
  else
    throw (parserError "E_EXPECTED_KEYWORD" token.span)

/-- Parse a source identifier, enforcing reserved-word and 128-code-point rules. -/
def parseIdentifier (tokens : List SourceToken) :
    Except SourceParserError (String × SourceLexSpan × List SourceToken) := do
  let some token := tokens.head? |
    throw (parserError "E_EXPECTED_IDENTIFIER" (currentSpan tokens))
  if token.kind != .identifier || reservedWords.contains token.value then
    throw (parserError "E_EXPECTED_IDENTIFIER" token.span)
  if token.value.toList.length > 128 then
    throw (parserError "E_INVALID_IDENTIFIER" token.span)
  match tokens with
  | _ :: rest => pure (token.value, token.span, rest)
  | [] => throw (parserError "E_EXPECTED_IDENTIFIER" token.span)

/--
The selected Except error instance implements MonadExcept.throw by the
corresponding Except.error constructor.
-/
theorem sourceParserThrow_eq {α : Type} (error : SourceParserError) :
    (MonadExcept.throw (ε := SourceParserError) error : Except SourceParserError α) =
      Except.error error := by
  rfl

/--
A successful identifier parse consumes one identifier token, returning its
spelling and span without changing the remaining token suffix.
-/
theorem parseIdentifier_success_shape
    {tokens : List SourceToken} {name : String}
    {span : SourceLexSpan} {remaining : List SourceToken}
    (accepted : parseIdentifier tokens = .ok (name, span, remaining)) :
    ∃ token, tokens = token :: remaining ∧
      token.kind = .identifier ∧ token.value = name ∧ token.span = span := by
  cases tokens with
  | nil =>
      simp [parseIdentifier, sourceParserThrow_eq] at accepted
  | cons token tail =>
      cases token with
      | mk kind value tokenSpan =>
          cases kind with
          | number =>
              have hKind :
                  (SourceTokenKind.number != SourceTokenKind.identifier) = true := by
                decide
              simp [parseIdentifier, hKind, sourceParserThrow_eq,
                Bind.bind, Except.bind] at accepted
          | symbol =>
              have hKind :
                  (SourceTokenKind.symbol != SourceTokenKind.identifier) = true := by
                decide
              simp [parseIdentifier, hKind, sourceParserThrow_eq,
                Bind.bind, Except.bind] at accepted
          | eof =>
              have hKind :
                  (SourceTokenKind.eof != SourceTokenKind.identifier) = true := by
                decide
              simp [parseIdentifier, hKind, sourceParserThrow_eq,
                Bind.bind, Except.bind] at accepted
          | identifier =>
              have hKind :
                  (SourceTokenKind.identifier != SourceTokenKind.identifier) = false := by
                decide
              by_cases hReserved : value ∈ reservedWords
              · simp [parseIdentifier, hKind, hReserved, sourceParserThrow_eq,
                  Bind.bind, Except.bind] at accepted
              · by_cases hTooLong : 128 < value.toList.length
                · simp [parseIdentifier, hKind, hReserved, hTooLong,
                    sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
                · simp [parseIdentifier, hKind, hReserved, hTooLong,
                    Pure.pure, Except.pure] at accepted
                  rcases accepted with ⟨rfl, rfl, rfl⟩
                  exact ⟨{ kind := .identifier, value := value, span := tokenSpan },
                    rfl, rfl, rfl, rfl⟩

/-- Convert bounded ASCII decimal digits to a natural number. -/
private def decimalNat (digits : List Char) : Nat :=
  digits.foldl
    (fun value digit => value * 10 + (digit.toNat - 48))
    0

/-- Parse a lexer NUMBER token, matching Fraction reduction and denominator checks. -/
private def parseRationalToken (token : SourceToken) (negative : Bool) :
    Except SourceParserError Rat := do
  let characters := token.value.toList
  if (characters.filter isAsciiDigit).length > 4096 then
    throw (parserError "E_NUMERIC_LITERAL_LIMIT" token.span)
  let (numeratorDigits, afterNumerator) := takeWhileChars isAsciiDigit characters
  let (denominatorDigits, malformed) :=
    match afterNumerator with
    | [] => (['1'], [])
    | '/' :: rest => (rest, [])
    | _ => ([], afterNumerator)
  if numeratorDigits.isEmpty || denominatorDigits.isEmpty ||
      !malformed.isEmpty || !(denominatorDigits.all isAsciiDigit) then
    throw (parserError "E_INVALID_RATIONAL" token.span)
  let numeratorMagnitude := Int.ofNat (decimalNat numeratorDigits)
  let numerator := if negative then -numeratorMagnitude else numeratorMagnitude
  let denominator := decimalNat denominatorDigits
  if denZero : denominator = 0 then
    throw (parserError "E_INVALID_RATIONAL" token.span)
  else
    pure (Rat.normalize numerator denominator denZero)

/-- Parse a bounded structural source type. -/
def parseSourceType (fuel depth : Nat) (tokens : List SourceToken) :
    Except SourceParserError (SourceType × List SourceToken) := do
  if depth > 128 then
    throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
  match fuel with
  | 0 =>
      throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
  | Nat.succ remainingFuel =>
      let some token := tokens.head? |
        throw (parserError "E_EXPECTED_TYPE" (currentSpan tokens))
      if token.kind != .identifier then
        throw (parserError "E_EXPECTED_TYPE" token.span)
      let rest := tokens.drop 1
      match token.value with
      | "Rat" => pure (.rat, rest)
      | "GaussianRat" => pure (.gaussianRat, rest)
      | "Bool" => pure (.bool, rest)
      | "Fn" =>
          let (_, afterOpen) ← expectSymbol rest "("
          let (domain, afterDomain) ←
            parseSourceType remainingFuel (depth + 1) afterOpen
          let (_, afterComma) ← expectSymbol afterDomain ","
          let (codomain, afterCodomain) ←
            parseSourceType remainingFuel (depth + 1) afterComma
          let (_, afterClose) ← expectSymbol afterCodomain ")"
          pure (.function domain codomain, afterClose)
      | _ => throw (parserError "E_UNKNOWN_TYPE" token.span)

/-- Exact list-suffix relation; source coordinates are retained. -/
def sourceTokenSuffix (remaining tokens : List SourceToken) : Prop :=
  ∃ consumed, tokens = consumed ++ remaining

/-- Suffix composition for successive parser stages. -/
theorem sourceTokenSuffix_trans
    {first middle last : List SourceToken}
    (hFirst : sourceTokenSuffix middle first)
    (hSecond : sourceTokenSuffix last middle) :
    sourceTokenSuffix last first := by
  obtain ⟨left, rfl⟩ := hFirst
  obtain ⟨right, rfl⟩ := hSecond
  exact ⟨left ++ right, by simp [List.append_assoc]⟩

/-- A successful identifier parse leaves an exact suffix of its input. -/
theorem parseIdentifier_success_suffix
    {tokens : List SourceToken} {name : String}
    {span : SourceLexSpan} {remaining : List SourceToken}
    (accepted : parseIdentifier tokens = .ok (name, span, remaining)) :
    sourceTokenSuffix remaining tokens := by
  obtain ⟨token, tokensEq, _, _, _⟩ :=
    parseIdentifier_success_shape accepted
  exact ⟨[token], by simp [tokensEq]⟩

/-- A successful keyword check leaves an exact suffix of its input. -/
theorem expectKeyword_success_suffix
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : expectKeyword tokens value = .ok (token, remaining)) :
    sourceTokenSuffix remaining tokens := by
  cases tokens with
  | nil =>
      simp [expectKeyword] at accepted
  | cons head tail =>
      by_cases isMatch :
          (head.kind == .identifier && head.value == value) = true
      · have parsed :
            expectKeyword (head :: tail) value = .ok (head, tail) := by
          simp [expectKeyword, isMatch, Pure.pure, Except.pure]
        rw [parsed] at accepted
        have pairEquality : (head, tail) = (token, remaining) := by
          injection accepted
        have remainingEq : remaining = tail :=
          (congrArg Prod.snd pairEquality).symm
        subst remaining
        exact ⟨[head], by simp⟩
      · simp [expectKeyword, isMatch, sourceParserThrow_eq] at accepted

/-- A successful punctuation check leaves an exact suffix of its input. -/
theorem expectSymbol_success_suffix
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : expectSymbol tokens value = .ok (token, remaining)) :
    sourceTokenSuffix remaining tokens := by
  cases tokens with
  | nil =>
      simp [expectSymbol] at accepted
  | cons head tail =>
      by_cases isMatch :
          (head.kind == .symbol && head.value == value) = true
      · have parsed :
            expectSymbol (head :: tail) value = .ok (head, tail) := by
          simp [expectSymbol, isMatch, Pure.pure, Except.pure]
        rw [parsed] at accepted
        have pairEquality : (head, tail) = (token, remaining) := by
          injection accepted
        have remainingEq : remaining = tail :=
          (congrArg Prod.snd pairEquality).symm
        subst remaining
        exact ⟨[head], by simp⟩
      · simp [expectSymbol, isMatch, sourceParserThrow_eq] at accepted

/--
Every successful bounded source-type parse leaves the exact unconsumed token
suffix unchanged. Unlike the token-shape theorem, this retains source spans.
-/
theorem parseSourceType_success_suffix :
    ∀ (fuel depth : Nat) (tokens : List SourceToken)
      (type : SourceType) (remaining : List SourceToken),
      parseSourceType fuel depth tokens = .ok (type, remaining) →
      sourceTokenSuffix remaining tokens := by
  intro fuel
  induction fuel with
  | zero =>
      intro depth tokens type remaining accepted
      by_cases depthTooLarge : 128 < depth
      · simp [parseSourceType, depthTooLarge, sourceParserThrow_eq,
          Bind.bind, Except.bind] at accepted
      · simp [parseSourceType, depthTooLarge, sourceParserThrow_eq,
          Bind.bind, Except.bind] at accepted
  | succ fuel ih =>
      intro depth tokens type remaining accepted
      by_cases depthTooLarge : 128 < depth
      · simp [parseSourceType, depthTooLarge, sourceParserThrow_eq,
          Bind.bind, Except.bind] at accepted
      · cases tokens with
        | nil =>
            simp [parseSourceType, depthTooLarge] at accepted
        | cons token tail =>
            cases token with
            | mk kind value span =>
                cases kind with
                | number =>
                    have kindMismatch :
                        (SourceTokenKind.number != SourceTokenKind.identifier) = true := by
                      decide
                    simp [parseSourceType, depthTooLarge, kindMismatch, sourceParserThrow_eq,
                      Bind.bind, Except.bind] at accepted
                | symbol =>
                    have kindMismatch :
                        (SourceTokenKind.symbol != SourceTokenKind.identifier) = true := by
                      decide
                    simp [parseSourceType, depthTooLarge, kindMismatch, sourceParserThrow_eq,
                      Bind.bind, Except.bind] at accepted
                | eof =>
                    have kindMismatch :
                        (SourceTokenKind.eof != SourceTokenKind.identifier) = true := by
                      decide
                    simp [parseSourceType, depthTooLarge, kindMismatch, sourceParserThrow_eq,
  Bind.bind, Except.bind] at accepted
                | identifier =>
                    have kindMatch :
                        (SourceTokenKind.identifier != SourceTokenKind.identifier) = false := by
                      decide
                    by_cases isRat : value = "Rat"
                    · have parsed :
                          parseSourceType (Nat.succ fuel) depth
                            (SourceToken.mk .identifier value span :: tail) =
                            .ok (.rat, tail) := by
                        simp [parseSourceType, depthTooLarge, kindMatch, isRat,
                          Pure.pure, Except.pure]
                      rw [parsed] at accepted
                      have pairEquality : (.rat, tail) = (type, remaining) := by
                        injection accepted
                      cases pairEquality
                      exact ⟨[SourceToken.mk .identifier value span], by simp⟩
                    · by_cases isGaussian : value = "GaussianRat"
                      · have parsed :
                            parseSourceType (Nat.succ fuel) depth
                              (SourceToken.mk .identifier value span :: tail) =
                              .ok (.gaussianRat, tail) := by
                          simp [parseSourceType, depthTooLarge, kindMatch, isGaussian,
                            Pure.pure, Except.pure]
                        rw [parsed] at accepted
                        have pairEquality :
                            (.gaussianRat, tail) = (type, remaining) := by
                          injection accepted
                        cases pairEquality
                        exact ⟨[SourceToken.mk .identifier value span], by simp⟩
                      · by_cases isBool : value = "Bool"
                        · have parsed :
                              parseSourceType (Nat.succ fuel) depth
                                (SourceToken.mk .identifier value span :: tail) =
                                .ok (.bool, tail) := by
                            simp [parseSourceType, depthTooLarge, kindMatch, isBool,
                              Pure.pure, Except.pure]
                          rw [parsed] at accepted
                          have pairEquality : (.bool, tail) = (type, remaining) := by
                            injection accepted
                          cases pairEquality
                          exact ⟨[SourceToken.mk .identifier value span], by simp⟩
                        · by_cases isFunction : value = "Fn"
                          · cases openResult : expectSymbol tail "(" with
                            | error error =>
                                simp [parseSourceType, depthTooLarge, kindMatch,
                                  isFunction, openResult, Bind.bind, Except.bind] at accepted
                            | ok openPair =>
                                obtain ⟨openToken, afterOpen⟩ := openPair
                                cases domainResult :
                                    parseSourceType fuel (depth + 1) afterOpen with
                                | error error =>
                                    simp [parseSourceType, depthTooLarge, kindMatch,
                                      isFunction, openResult, domainResult,
                                      Bind.bind, Except.bind] at accepted
                                | ok domainPair =>
                                    obtain ⟨domain, afterDomain⟩ := domainPair
                                    cases commaResult : expectSymbol afterDomain "," with
                                    | error error =>
                                        simp [parseSourceType, depthTooLarge, kindMatch,
                                          isFunction, openResult, domainResult, commaResult,
                                          Bind.bind, Except.bind] at accepted
                                    | ok commaPair =>
                                        obtain ⟨commaToken, afterComma⟩ := commaPair
                                        cases codomainResult :
                                            parseSourceType fuel (depth + 1) afterComma with
                                        | error error =>
                                            simp [parseSourceType, depthTooLarge, kindMatch,
                                              isFunction, openResult, domainResult, commaResult,
                                              codomainResult, Bind.bind, Except.bind] at accepted
                                        | ok codomainPair =>
                                            obtain ⟨codomain, afterCodomain⟩ := codomainPair
                                            cases closeResult :
                                                expectSymbol afterCodomain ")" with
                                            | error error =>
                                                simp [parseSourceType, depthTooLarge, kindMatch,
                                                  isFunction, openResult, domainResult, commaResult,
                                                  codomainResult, closeResult,
                                                  Bind.bind, Except.bind] at accepted
                                            | ok closePair =>
                                                obtain ⟨closeToken, afterClose⟩ := closePair
                                                have parsed :
                                                    parseSourceType (Nat.succ fuel) depth
                                                      (SourceToken.mk .identifier value span :: tail) =
                                                      .ok (.function domain codomain, afterClose) := by
                                                  simp [parseSourceType, depthTooLarge, kindMatch,
                                                    isFunction, openResult, domainResult,
                                                    commaResult, codomainResult, closeResult,
                                                    Bind.bind, Pure.pure, Except.bind, Except.pure]
                                                rw [parsed] at accepted
                                                have pairEquality :
                                                    (.function domain codomain, afterClose) =
                                                      (type, remaining) := by
                                                  injection accepted
                                                cases pairEquality
                                                have openSuffix :=
                                                  expectSymbol_success_suffix openResult
                                                have domainSuffix :=
                                                  ih (depth + 1) afterOpen domain afterDomain domainResult
                                                have commaSuffix :=
                                                  expectSymbol_success_suffix commaResult
                                                have codomainSuffix :=
                                                  ih (depth + 1) afterComma codomain afterCodomain codomainResult
                                                have closeSuffix :=
                                                  expectSymbol_success_suffix closeResult
                                                have suffixFromTail :=
                                                  sourceTokenSuffix_trans
                                                    (sourceTokenSuffix_trans
                                                      (sourceTokenSuffix_trans
                                                        (sourceTokenSuffix_trans openSuffix domainSuffix)
                                                        commaSuffix)
                                                      codomainSuffix)
                                                    closeSuffix
                                                have tailSuffix :
                                                    sourceTokenSuffix tail
                                                      (SourceToken.mk .identifier value span :: tail) := by
                                                  exact ⟨[SourceToken.mk .identifier value span], by simp⟩
                                                exact sourceTokenSuffix_trans tailSuffix suffixFromTail
                          · simp [parseSourceType, depthTooLarge, kindMatch, sourceParserThrow_eq,
                                Bind.bind, Except.bind] at accepted



/-- Recover the structural source span from a parsed expression. -/
def parsedExprSpan : ParsedExpr → SourceLexSpan
  | .number _ span => span
  | .boolean _ span => span
  | .name _ span => span
  | .binary _ _ _ span => span
  | .call _ _ span => span
  | .lambda _ _ _ span => span
  | .localLet _ _ _ _ span => span

/-- Replace only the outer span of a parenthesized expression, as Python dataclasses.replace does. -/
def setParsedExprSpan (expression : ParsedExpr) (span : SourceLexSpan) : ParsedExpr :=
  match expression with
  | .number value _ => .number value span
  | .boolean value _ => .boolean value span
  | .name name _ => .name name span
  | .binary operator left right _ => .binary operator left right span
  | .call function argument _ => .call function argument span
  | .lambda parameter domain body _ => .lambda parameter domain body span
  | .localLet name declaredType value body _ =>
      .localLet name declaredType value body span

private def operatorPrecedence (token : SourceToken) : Option Nat :=
  if token.kind != .symbol then none
  else
    match token.value with
    | "==" => some 5
    | "+" => some 10
    | "*" => some 20
    | _ => none

mutual
  /--
  Precedence-climbing expression parser. The explicit fuel bounds parser work;
  the separate depth counter mirrors Python's recursive expression/type limit.
  -/
  def parseExpression (fuel depth minimumPrecedence : Nat)
      (tokens : List SourceToken) :
      Except SourceParserError (ParsedExpr × List SourceToken) := do
    if depth > 128 then
      throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
    match fuel with
    | 0 => throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
    | Nat.succ remainingFuel =>
        match expectKeyword tokens "lambda" with
        | .ok (start, afterLambda) =>
            let (parameter, _, afterParameter) ← parseIdentifier afterLambda
            let (_, afterColon) ← expectSymbol afterParameter ":"
            let (domain, afterDomain) ← parseSourceType 128 1 afterColon
            let (_, afterArrow) ← expectSymbol afterDomain "=>"
            let (body, afterBody) ←
              parseExpression remainingFuel (depth + 1) 0 afterArrow
            let expression := ParsedExpr.lambda parameter domain body
              (coverSpan start.span (parsedExprSpan body))
            parseExpressionRest remainingFuel depth minimumPrecedence expression afterBody
        | .error _ =>
            match expectKeyword tokens "let" with
            | .ok (start, afterLet) =>
                let (name, _, afterName) ← parseIdentifier afterLet
                let (_, afterColon) ← expectSymbol afterName ":"
                let (declaredType, afterType) ← parseSourceType 128 1 afterColon
                let (_, afterEquals) ← expectSymbol afterType "="
                let (value, afterValue) ←
                  parseExpression remainingFuel (depth + 1) 0 afterEquals
                let (_, afterIn) ← expectKeyword afterValue "in"
                let (body, afterBody) ←
                  parseExpression remainingFuel (depth + 1) 0 afterIn
                let expression := ParsedExpr.localLet name declaredType value body
                  (coverSpan start.span (parsedExprSpan body))
                parseExpressionRest remainingFuel depth minimumPrecedence expression afterBody
            | .error _ =>
                parseExpressionPrefix remainingFuel depth minimumPrecedence tokens


  /-- Prefix worker used by the precedence-climbing expression parser. -/
  private def parseExpressionPrefix (fuel depth minimumPrecedence : Nat)
      (tokens : List SourceToken) :
      Except SourceParserError (ParsedExpr × List SourceToken) := do
    match fuel with
    | 0 => throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
    | Nat.succ remainingFuel => do
        let some token := tokens.head? |
          throw (parserError "E_EXPECTED_EXPRESSION" (currentSpan tokens))
        let rest := tokens.drop 1
        let (expression, remaining) ←
          if token.kind == .number then
            let value ← parseRationalToken token false
            pure (ParsedExpr.number value token.span, rest)
          else if token.kind == .symbol && token.value == "-" then
            let some numberToken := rest.head? |
              throw (parserError "E_INVALID_UNARY_MINUS" (currentSpan rest))
            if numberToken.kind != .number then
              throw (parserError "E_INVALID_UNARY_MINUS" numberToken.span)
            let value ← parseRationalToken numberToken true
            pure (ParsedExpr.number value
              (coverSpan token.span numberToken.span), rest.drop 1)
          else if token.kind == .identifier && token.value == "true" then
            pure (ParsedExpr.boolean true token.span, rest)
          else if token.kind == .identifier && token.value == "false" then
            pure (ParsedExpr.boolean false token.span, rest)
          else if token.kind == .symbol && token.value == "(" then
            let (inner, afterInner) ←
              parseExpression remainingFuel (depth + 1) 0 rest
            let (close, afterClose) ← expectSymbol afterInner ")"
            pure (setParsedExprSpan inner (coverSpan token.span close.span), afterClose)
          else if token.kind == .identifier && !(reservedWords.contains token.value) then
            if token.value.toList.length > 128 then
              throw (parserError "E_INVALID_IDENTIFIER" token.span)
            pure (ParsedExpr.name token.value token.span, rest)
          else
            throw (parserError "E_EXPECTED_EXPRESSION" token.span)
        parseExpressionRest remainingFuel depth minimumPrecedence expression remaining

  /-- Continues a parsed expression with call and infix-operator suffixes. -/
  private def parseExpressionRest (fuel depth minimumPrecedence : Nat)
      (left : ParsedExpr) (tokens : List SourceToken) :
      Except SourceParserError (ParsedExpr × List SourceToken) := do
    match fuel with
    | 0 => throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
    | Nat.succ remainingFuel =>
        match tokens with
        | token :: rest =>
            if token.kind == .symbol && token.value == "(" && minimumPrecedence <= 30 then
              let (argument, afterArgument) ←
                parseExpression remainingFuel (depth + 1) 0 rest
              let (close, afterClose) ← expectSymbol afterArgument ")"
              let applied := ParsedExpr.call left argument
                (coverSpan (parsedExprSpan left) close.span)
              parseExpressionRest remainingFuel depth minimumPrecedence applied afterClose
            else
              match operatorPrecedence token with
              | some precedence =>
                  if precedence >= minimumPrecedence then
                    let (right, afterRight) ←
                      parseExpression remainingFuel (depth + 1)
                        (precedence + 1) rest
                    let combined := ParsedExpr.binary token.value left right
                      (coverSpan (parsedExprSpan left) (parsedExprSpan right))
                    parseExpressionRest remainingFuel depth minimumPrecedence combined afterRight
                  else
                    pure (left, tokens)
              | none => pure (left, tokens)
        | [] => pure (left, [])

end
/--
A successful lambda declaration branch preserves the exact source-token suffix.
Each parser stage contributes its own suffix fact; composition follows source
order and the final expression is handed to the rest parser.
-/
theorem parseExpressionLambda_success_suffix
    {fuel depth minimumPrecedence : Nat}
    (expressionSuffix :
      ∀ depth minimumPrecedence tokens expression remaining,
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    {tokens afterLambda afterParameter afterColon afterType afterArrow afterBody remaining : List SourceToken}
    {start : SourceToken} {parameter : String} {parameterSpan : SourceLexSpan}
    {colon arrow : SourceToken} {domain : SourceType} {body result : ParsedExpr}
    (hStart : expectKeyword tokens "lambda" = .ok (start, afterLambda))
    (hParameter :
      parseIdentifier afterLambda = .ok (parameter, parameterSpan, afterParameter))
    (hColon : expectSymbol afterParameter ":" = .ok (colon, afterColon))
    (hDomain : parseSourceType 128 1 afterColon = .ok (domain, afterType))
    (hArrow : expectSymbol afterType "=>" = .ok (arrow, afterArrow))
    (hBody :
      parseExpression fuel (depth + 1) 0 afterArrow = .ok (body, afterBody))
    (hRest :
      parseExpressionRest fuel depth minimumPrecedence
        (ParsedExpr.lambda parameter domain body
          (coverSpan start.span (parsedExprSpan body))) afterBody =
        .ok (result, remaining)) :
    sourceTokenSuffix remaining tokens := by
  have s1 := expectKeyword_success_suffix hStart
  have s2 := parseIdentifier_success_suffix hParameter
  have s3 := expectSymbol_success_suffix hColon
  have s4 := parseSourceType_success_suffix 128 1 afterColon domain afterType hDomain
  have s5 := expectSymbol_success_suffix hArrow
  have s6 := expressionSuffix (depth + 1) 0 afterArrow body afterBody hBody
  have s7 := restSuffix depth minimumPrecedence
    (ParsedExpr.lambda parameter domain body
      (coverSpan start.span (parsedExprSpan body))) afterBody result remaining hRest
  exact sourceTokenSuffix_trans s1
    (sourceTokenSuffix_trans s2
      (sourceTokenSuffix_trans s3
        (sourceTokenSuffix_trans s4
          (sourceTokenSuffix_trans s5
            (sourceTokenSuffix_trans s6 s7)))))

/--
A successful local-let expression branch preserves the exact token suffix.
The initializer and body are parsed recursively, and their suffix facts are
composed with the type, delimiter, and keyword parser suffixes.
-/
theorem parseExpressionLet_success_suffix
    {fuel depth minimumPrecedence : Nat}
    (expressionSuffix :
      ∀ depth minimumPrecedence tokens expression remaining,
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    {tokens afterLet afterName afterColon afterType afterEquals afterValue afterIn afterBody remaining : List SourceToken}
    {start : SourceToken} {name : String} {nameSpan : SourceLexSpan}
    {colon equals inToken : SourceToken} {declaredType : SourceType}
    {value body result : ParsedExpr}
    (hStart : expectKeyword tokens "let" = .ok (start, afterLet))
    (hName : parseIdentifier afterLet = .ok (name, nameSpan, afterName))
    (hColon : expectSymbol afterName ":" = .ok (colon, afterColon))
    (hType : parseSourceType 128 1 afterColon = .ok (declaredType, afterType))
    (hEquals : expectSymbol afterType "=" = .ok (equals, afterEquals))
    (hValue :
      parseExpression fuel (depth + 1) 0 afterEquals = .ok (value, afterValue))
    (hIn : expectKeyword afterValue "in" = .ok (inToken, afterIn))
    (hBody :
      parseExpression fuel (depth + 1) 0 afterIn = .ok (body, afterBody))
    (hRest :
      parseExpressionRest fuel depth minimumPrecedence
        (ParsedExpr.localLet name declaredType value body
          (coverSpan start.span (parsedExprSpan body))) afterBody =
        .ok (result, remaining)) :
    sourceTokenSuffix remaining tokens := by
  have s1 := expectKeyword_success_suffix hStart
  have s2 := parseIdentifier_success_suffix hName
  have s3 := expectSymbol_success_suffix hColon
  have s4 := parseSourceType_success_suffix 128 1 afterColon declaredType afterType hType
  have s5 := expectSymbol_success_suffix hEquals
  have s6 := expressionSuffix (depth + 1) 0 afterEquals value afterValue hValue
  have s7 := expectKeyword_success_suffix hIn
  have s8 := expressionSuffix (depth + 1) 0 afterIn body afterBody hBody
  have s9 := restSuffix depth minimumPrecedence
    (ParsedExpr.localLet name declaredType value body
      (coverSpan start.span (parsedExprSpan body))) afterBody result remaining hRest
  exact sourceTokenSuffix_trans s1
    (sourceTokenSuffix_trans s2
      (sourceTokenSuffix_trans s3
        (sourceTokenSuffix_trans s4
          (sourceTokenSuffix_trans s5
            (sourceTokenSuffix_trans s6
              (sourceTokenSuffix_trans s7
                (sourceTokenSuffix_trans s8 s9)))))))



/-- Any classified infix operator is represented by a symbol token. -/
theorem operatorPrecedence_some_isSymbol
    {token : SourceToken} {precedence : Nat}
    (accepted : operatorPrecedence token = some precedence) :
    token.kind = .symbol := by
  cases token with
  | mk kind value span =>
      cases kind with
      | number =>
          have kindMismatch :
              (SourceTokenKind.number != SourceTokenKind.symbol) = true := by
            decide
          simp [operatorPrecedence, kindMismatch] at accepted
      | identifier =>
          have kindMismatch :
              (SourceTokenKind.identifier != SourceTokenKind.symbol) = true := by
            decide
          simp [operatorPrecedence, kindMismatch] at accepted
      | eof =>
          have kindMismatch :
              (SourceTokenKind.eof != SourceTokenKind.symbol) = true := by
            decide
          simp [operatorPrecedence, kindMismatch] at accepted
      | symbol => rfl

/--
When a token is neither a call opener nor a recognized infix operator,
the precedence-climbing rest parser returns the left expression and leaves
the token stream untouched.
-/
theorem parseExpressionRest_stops_at_unrecognized_token
    (fuel depth minimumPrecedence : Nat) (left : ParsedExpr)
    (token : SourceToken) (tail : List SourceToken)
    (notCall :
      (token.kind == .symbol && token.value == "(" &&
        minimumPrecedence <= 30) = false)
    (notOperator : operatorPrecedence token = none) :
    parseExpressionRest (fuel + 1) depth minimumPrecedence left
      (token :: tail) = .ok (left, token :: tail) := by
  simp [parseExpressionRest, notCall, notOperator, Pure.pure, Except.pure]

/-- With no tokens remaining, the rest parser returns its left operand. -/
theorem parseExpressionRest_stops_at_end
    (fuel depth minimumPrecedence : Nat) (left : ParsedExpr) :
    parseExpressionRest (fuel + 1) depth minimumPrecedence left [] =
      .ok (left, []) := by
  simp [parseExpressionRest, Pure.pure, Except.pure]

/--
One recursive step of the precedence-climbing rest parser preserves the exact
unconsumed token suffix, assuming the expression and rest subparsers do so
at the smaller fuel bound.
-/
theorem parseExpressionRest_success_suffix_step
    {fuel : Nat}
    (expressionSuffix :
      ∀ depth minimumPrecedence tokens expression remaining,
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (left : ParsedExpr)
    (token : SourceToken) (tail : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (accepted :
      parseExpressionRest (fuel + 1) depth minimumPrecedence left
        (token :: tail) = .ok (expression, remaining)) :
    sourceTokenSuffix remaining (token :: tail) := by
  by_cases isCall :
      (token.kind == .symbol && token.value == "(" &&
        minimumPrecedence <= 30) = true
  · cases argumentResult :
      parseExpression fuel (depth + 1) 0 tail with
    | error argumentError =>
        simp [parseExpressionRest, isCall, argumentResult,
          Bind.bind, Except.bind] at accepted
    | ok argumentPair =>
        obtain ⟨argument, afterArgument⟩ := argumentPair
        cases closeResult : expectSymbol afterArgument ")" with
        | error closeError =>
            simp [parseExpressionRest, isCall, argumentResult, closeResult,
              Bind.bind, Except.bind] at accepted
        | ok closePair =>
            obtain ⟨closeToken, afterClose⟩ := closePair
            let called := ParsedExpr.call left argument
              (coverSpan (parsedExprSpan left) closeToken.span)
            cases restResult :
                parseExpressionRest fuel depth minimumPrecedence called afterClose with
            | error restError =>
                simp [parseExpressionRest, isCall, argumentResult, closeResult,
                  restResult, called, Bind.bind, Except.bind] at accepted
            | ok restPair =>
                obtain ⟨finalExpression, finalRemaining⟩ := restPair
                have parsed :
                    parseExpressionRest (fuel + 1) depth minimumPrecedence left
                      (token :: tail) =
                      .ok (finalExpression, finalRemaining) := by
                  simp [parseExpressionRest, isCall, argumentResult, closeResult,
                    restResult, called, Bind.bind, Except.bind,
                    Pure.pure, Except.pure]
                rw [parsed] at accepted
                have pairEquality :
                    (finalExpression, finalRemaining) = (expression, remaining) := by
                  injection accepted
                have remainingEq : remaining = finalRemaining :=
                  (congrArg Prod.snd pairEquality).symm
                subst remaining
                have headSuffix : sourceTokenSuffix tail (token :: tail) := by
                  exact ⟨[token], by simp⟩
                have argumentSuffix :=
                  expressionSuffix (depth + 1) 0 tail argument afterArgument argumentResult
                have closeSuffix := expectSymbol_success_suffix closeResult
                have restSuffix' :=
                  restSuffix depth minimumPrecedence called afterClose
                    finalExpression finalRemaining restResult
                exact sourceTokenSuffix_trans headSuffix
                  (sourceTokenSuffix_trans argumentSuffix
                    (sourceTokenSuffix_trans closeSuffix restSuffix'))
  · cases operatorResult : operatorPrecedence token with
    | none =>
        have parsed :
            parseExpressionRest (fuel + 1) depth minimumPrecedence left
              (token :: tail) = .ok (left, token :: tail) := by
          simp [parseExpressionRest, isCall, operatorResult,
            Pure.pure, Except.pure]
        rw [parsed] at accepted
        have pairEquality : (left, token :: tail) = (expression, remaining) := by
          injection accepted
        have remainingEq : remaining = token :: tail :=
          (congrArg Prod.snd pairEquality).symm
        subst remaining
        exact ⟨[], by simp⟩
    | some precedence =>
        by_cases operatorAllowed : precedence >= minimumPrecedence
        · cases rightResult :
            parseExpression fuel (depth + 1) (precedence + 1) tail with
          | error rightError =>
              simp [parseExpressionRest, isCall, operatorResult, operatorAllowed,
                rightResult, Bind.bind, Except.bind] at accepted
          | ok rightPair =>
              obtain ⟨rightExpression, afterRight⟩ := rightPair
              let combined := ParsedExpr.binary token.value left rightExpression
                (coverSpan (parsedExprSpan left) (parsedExprSpan rightExpression))
              cases restResult :
                  parseExpressionRest fuel depth minimumPrecedence combined afterRight with
              | error restError =>
                  simp [parseExpressionRest, isCall, operatorResult, operatorAllowed,
                    rightResult, restResult, combined, Bind.bind, Except.bind] at accepted
              | ok restPair =>
                  obtain ⟨finalExpression, finalRemaining⟩ := restPair
                  have parsed :
                      parseExpressionRest (fuel + 1) depth minimumPrecedence left
                        (token :: tail) = .ok (finalExpression, finalRemaining) := by
                    simp [parseExpressionRest, isCall, operatorResult, operatorAllowed,
                      rightResult, restResult, combined, Bind.bind, Except.bind,
                      Pure.pure, Except.pure]
                  rw [parsed] at accepted
                  have pairEquality :
                      (finalExpression, finalRemaining) = (expression, remaining) := by
                    injection accepted
                  have remainingEq : remaining = finalRemaining :=
                    (congrArg Prod.snd pairEquality).symm
                  subst remaining
                  have headSuffix : sourceTokenSuffix tail (token :: tail) := by
                    exact ⟨[token], by simp⟩
                  have rightSuffix :=
                    expressionSuffix (depth + 1) (precedence + 1) tail
                      rightExpression afterRight rightResult
                  have restSuffix' :=
                    restSuffix depth minimumPrecedence combined afterRight
                      finalExpression finalRemaining restResult
                  exact sourceTokenSuffix_trans headSuffix
                    (sourceTokenSuffix_trans rightSuffix restSuffix')
        · have parsed :
              parseExpressionRest (fuel + 1) depth minimumPrecedence left
                (token :: tail) = .ok (left, token :: tail) := by
            simp [parseExpressionRest, isCall, operatorResult, operatorAllowed,
              Pure.pure, Except.pure]
          rw [parsed] at accepted
          have pairEquality : (left, token :: tail) = (expression, remaining) := by
            injection accepted
          have remainingEq : remaining = token :: tail :=
            (congrArg Prod.snd pairEquality).symm
          subst remaining
          exact ⟨[], by simp⟩

/--
A successful bounded rest parse always leaves an exact input suffix.
The empty input returns the left expression unchanged; a nonempty input is
handled by the already-proved one-step preservation lemma.
-/
theorem parseExpressionRest_success_suffix
    {fuel : Nat}
    (expressionSuffix :
      ∀ depth minimumPrecedence tokens expression remaining,
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (left : ParsedExpr)
    (tokens : List SourceToken) (expression : ParsedExpr)
    (remaining : List SourceToken)
    (accepted :
      parseExpressionRest (fuel + 1) depth minimumPrecedence left tokens =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining tokens := by
  cases tokens with
  | nil =>
      have parsed := parseExpressionRest_stops_at_end fuel depth minimumPrecedence left
      rw [parsed] at accepted
      have pairEquality : (left, []) = (expression, remaining) := by
        injection accepted
      have remainingEq : remaining = [] :=
        (congrArg Prod.snd pairEquality).symm
      subst remaining
      exact ⟨[], by simp⟩
  | cons token tail =>
      exact parseExpressionRest_success_suffix_step
        expressionSuffix restSuffix depth minimumPrecedence left
        token tail expression remaining accepted

/--
The numeric prefix branch consumes exactly its leading number token, then
inherits suffix preservation from the precedence-climbing rest parser.
-/
theorem parseExpressionPrefix_number_success_suffix
    {fuel : Nat}
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (token : SourceToken) (tail : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (isNumber : (token.kind == .number) = true)
    (accepted :
      parseExpressionPrefix (fuel + 1) depth minimumPrecedence (token :: tail) =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining (token :: tail) := by
  cases numberResult : parseRationalToken token false with
  | error numberError =>
      simp [parseExpressionPrefix, isNumber, numberResult,
        Bind.bind, Except.bind] at accepted
  | ok numberValue =>
      cases restResult :
          parseExpressionRest fuel depth minimumPrecedence
            (ParsedExpr.number numberValue token.span) tail with
      | error restError =>
          simp [parseExpressionPrefix, isNumber, numberResult, restResult,
            Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
      | ok restPair =>
          obtain ⟨finalExpression, finalRemaining⟩ := restPair
          have parsed :
              parseExpressionPrefix (fuel + 1) depth minimumPrecedence
                (token :: tail) = .ok (finalExpression, finalRemaining) := by
            simp [parseExpressionPrefix, isNumber, numberResult, restResult,
              Bind.bind, Except.bind, Pure.pure, Except.pure]
          rw [parsed] at accepted
          have pairEquality :
              (finalExpression, finalRemaining) = (expression, remaining) := by
            injection accepted
          have remainingEq : remaining = finalRemaining :=
            (congrArg Prod.snd pairEquality).symm
          subst remaining
          have headSuffix : sourceTokenSuffix tail (token :: tail) := by
            exact ⟨[token], by simp⟩
          have restSuffix' :=
            restSuffix depth minimumPrecedence
              (ParsedExpr.number numberValue token.span) tail
              finalExpression finalRemaining restResult
          exact sourceTokenSuffix_trans headSuffix restSuffix'

/-- Token-kind boolean equality agrees with decidable equality. -/
private theorem sourceTokenKind_beq_eq (left right : SourceTokenKind) :
    (left == right) = decide (left = right) := by
  cases left <;> cases right <;> decide

/-- Boolean inequality on token kinds agrees with decidable disequality. -/
private theorem sourceTokenKind_bne_eq (left right : SourceTokenKind) :
    (left != right) = decide (left ≠ right) := by
  cases left <;> cases right <;> decide

/-- Extract a token's kind and spelling from the corresponding boolean guard. -/
private theorem sourceTokenKindValue_eq
    {token : SourceToken} {kind : SourceTokenKind} {value : String}
    (guardAccepted : (token.kind == kind && token.value == value) = true) :
    token.kind = kind ∧ token.value = value := by
  cases kindMatch : (token.kind == kind) with
  | false =>
      simp [kindMatch] at guardAccepted
  | true =>
      cases valueMatch : (token.value == value) with
      | false =>
          simp [kindMatch, valueMatch] at guardAccepted
      | true =>
          constructor
          · simpa [sourceTokenKind_beq_eq] using kindMatch
          · simpa using valueMatch

/--
The unary-minus numeric prefix consumes exactly its two leading tokens,
then inherits suffix preservation from the precedence-climbing rest parser.
-/
theorem parseExpressionPrefix_unaryMinus_success_suffix
    {fuel : Nat}
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat)
    (minusToken numberToken : SourceToken) (tail : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (isMinus :
      (minusToken.kind == .symbol && minusToken.value == "-") = true)
    (isNumber : (numberToken.kind == .number) = true)
    (accepted :
      parseExpressionPrefix (fuel + 1) depth minimumPrecedence
        (minusToken :: numberToken :: tail) = .ok (expression, remaining)) :
    sourceTokenSuffix remaining (minusToken :: numberToken :: tail) := by
  have minusProperties := sourceTokenKindValue_eq isMinus
  have numberKind : numberToken.kind = .number := by
    simpa [sourceTokenKind_beq_eq, sourceTokenKind_bne_eq] using isNumber
  cases numberResult : parseRationalToken numberToken true with
  | error numberError =>
      simp [parseExpressionPrefix, minusProperties.1, minusProperties.2,
        numberKind, numberResult, Bind.bind, Except.bind,
        sourceTokenKind_beq_eq, sourceTokenKind_bne_eq] at accepted
  | ok numberValue =>
      let negativeExpression := ParsedExpr.number numberValue
        (coverSpan minusToken.span numberToken.span)
      cases restResult :
          parseExpressionRest fuel depth minimumPrecedence negativeExpression tail with
      | error restError =>
          simp [parseExpressionPrefix, minusProperties.1, minusProperties.2,
            numberKind, numberResult, restResult, negativeExpression,
            Bind.bind, Except.bind, Pure.pure, Except.pure,
            sourceTokenKind_beq_eq, sourceTokenKind_bne_eq] at accepted
      | ok restPair =>
          obtain ⟨finalExpression, finalRemaining⟩ := restPair
          have parsed :
              parseExpressionPrefix (fuel + 1) depth minimumPrecedence
                (minusToken :: numberToken :: tail) =
                  .ok (finalExpression, finalRemaining) := by
            simp [parseExpressionPrefix, minusProperties.1, minusProperties.2,
              numberKind, numberResult, restResult, negativeExpression,
              Bind.bind, Except.bind, Pure.pure, Except.pure,
              sourceTokenKind_beq_eq, sourceTokenKind_bne_eq]
          rw [parsed] at accepted
          have pairEquality :
              (finalExpression, finalRemaining) = (expression, remaining) := by
            injection accepted
          have remainingEq : remaining = finalRemaining :=
            (congrArg Prod.snd pairEquality).symm
          subst remaining
          have headSuffix :
              sourceTokenSuffix tail (minusToken :: numberToken :: tail) := by
            exact ⟨[minusToken, numberToken], by simp⟩
          have restSuffix' :=
            restSuffix depth minimumPrecedence negativeExpression tail
              finalExpression finalRemaining restResult
          exact sourceTokenSuffix_trans headSuffix restSuffix'

/--
The true boolean-literal prefix branch consumes its identifier token,
then inherits suffix preservation from the rest parser.
-/
theorem parseExpressionPrefix_true_success_suffix
    {fuel : Nat}
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (token : SourceToken) (tail : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (isTrue : (token.kind == .identifier && token.value == "true") = true)
    (accepted :
      parseExpressionPrefix (fuel + 1) depth minimumPrecedence (token :: tail) =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining (token :: tail) := by
  have isIdentifierKind : token.kind = .identifier := by
    cases kindMatch : (token.kind == .identifier) with
    | false =>
        simp [kindMatch] at isTrue
    | true =>
        simpa [sourceTokenKind_beq_eq] using kindMatch
  have isTrueValue : token.value = "true" := by
    cases kindMatch : (token.kind == .identifier) with
    | false =>
        simp [kindMatch] at isTrue
    | true =>
        cases valueMatch : (token.value == "true") with
        | false =>
            simp [kindMatch, valueMatch] at isTrue
        | true =>
            simpa using valueMatch
  cases restResult :
      parseExpressionRest fuel depth minimumPrecedence
        (ParsedExpr.boolean true token.span) tail with
  | error restError =>
      simp [parseExpressionPrefix, isIdentifierKind, isTrueValue,
        restResult, Bind.bind, Except.bind, Pure.pure, Except.pure,
        sourceTokenKind_beq_eq] at accepted
  | ok restPair =>
      obtain ⟨finalExpression, finalRemaining⟩ := restPair
      have parsed :
          parseExpressionPrefix (fuel + 1) depth minimumPrecedence
            (token :: tail) = .ok (finalExpression, finalRemaining) := by
        simp [parseExpressionPrefix, isIdentifierKind, isTrueValue,
          restResult, Bind.bind, Except.bind, Pure.pure, Except.pure,
          sourceTokenKind_beq_eq]
      rw [parsed] at accepted
      have pairEquality :
          (finalExpression, finalRemaining) = (expression, remaining) := by
        injection accepted
      have remainingEq : remaining = finalRemaining :=
        (congrArg Prod.snd pairEquality).symm
      subst remaining
      have headSuffix : sourceTokenSuffix tail (token :: tail) := by
        exact ⟨[token], by simp⟩
      have restSuffix' :=
        restSuffix depth minimumPrecedence
          (ParsedExpr.boolean true token.span) tail finalExpression finalRemaining restResult
      exact sourceTokenSuffix_trans headSuffix restSuffix'



/--
A parenthesized expression prefix preserves the exact suffix: it consumes
the opening token, parses the inner expression, consumes the closing token,
and delegates the remaining suffix to the rest parser.
-/
theorem parseExpressionPrefix_parenthesized_success_suffix
    {fuel : Nat}
    (expressionSuffix :
      ∀ depth minimumPrecedence tokens expression remaining,
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (openToken : SourceToken) (tail : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (isOpen : (openToken.kind == .symbol && openToken.value == "(") = true)
    (accepted :
      parseExpressionPrefix (fuel + 1) depth minimumPrecedence (openToken :: tail) =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining (openToken :: tail) := by
  have openProperties := sourceTokenKindValue_eq isOpen
  cases innerResult :
      parseExpression fuel (depth + 1) 0 tail with
  | error innerError =>
      simp [parseExpressionPrefix, openProperties.1, openProperties.2,
        innerResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq] at accepted
  | ok innerPair =>
      obtain ⟨innerExpression, afterInner⟩ := innerPair
      cases closeResult : expectSymbol afterInner ")" with
      | error closeError =>
          simp [parseExpressionPrefix, openProperties.1, openProperties.2,
            innerResult, closeResult, Bind.bind, Except.bind,
            sourceTokenKind_beq_eq] at accepted
      | ok closePair =>
          obtain ⟨closeToken, afterClose⟩ := closePair
          let groupedExpression := setParsedExprSpan innerExpression
            (coverSpan openToken.span closeToken.span)
          cases restResult :
              parseExpressionRest fuel depth minimumPrecedence groupedExpression afterClose with
          | error restError =>
              simp [parseExpressionPrefix, openProperties.1, openProperties.2,
                innerResult, closeResult, restResult, groupedExpression,
                Bind.bind, Except.bind, Pure.pure, Except.pure,
                sourceTokenKind_beq_eq] at accepted
          | ok restPair =>
              obtain ⟨finalExpression, finalRemaining⟩ := restPair
              have parsed :
                  parseExpressionPrefix (fuel + 1) depth minimumPrecedence
                    (openToken :: tail) = .ok (finalExpression, finalRemaining) := by
                simp [parseExpressionPrefix, openProperties.1, openProperties.2,
                  innerResult, closeResult, restResult, groupedExpression,
                  Bind.bind, Except.bind, Pure.pure, Except.pure,
                  sourceTokenKind_beq_eq]
              rw [parsed] at accepted
              have pairEquality :
                  (finalExpression, finalRemaining) = (expression, remaining) := by
                injection accepted
              have remainingEq : remaining = finalRemaining :=
                (congrArg Prod.snd pairEquality).symm
              subst remaining
              have headSuffix : sourceTokenSuffix tail (openToken :: tail) := by
                exact ⟨[openToken], by simp⟩
              have innerSuffix :=
                expressionSuffix (depth + 1) 0 tail innerExpression afterInner innerResult
              have closeSuffix := expectSymbol_success_suffix closeResult
              have restSuffix' :=
                restSuffix depth minimumPrecedence groupedExpression afterClose
                  finalExpression finalRemaining restResult
              exact sourceTokenSuffix_trans headSuffix
                (sourceTokenSuffix_trans innerSuffix
                  (sourceTokenSuffix_trans closeSuffix restSuffix'))

/--
A non-reserved identifier prefix consumes its token, then inherits suffix
preservation from the precedence-climbing rest parser.
-/
theorem parseExpressionPrefix_name_success_suffix
    {fuel : Nat}
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (token : SourceToken) (tail : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (isIdentifier : (token.kind == .identifier) = true)
    (notReserved : reservedWords.contains token.value = false)
    (notTooLong : ¬ 128 < token.value.toList.length)
    (accepted :
      parseExpressionPrefix (fuel + 1) depth minimumPrecedence (token :: tail) =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining (token :: tail) := by
  have kindIsIdentifier : token.kind = .identifier := by
    simpa [sourceTokenKind_beq_eq] using isIdentifier
  have notReservedProp : ¬ token.value ∈ reservedWords := by
    intro isReserved
    have containsTrue : reservedWords.contains token.value = true :=
      (List.contains_iff_mem).2 isReserved
    rw [containsTrue] at notReserved
    cases notReserved
  have notTrue : token.value ≠ "true" := by
    intro valueIsTrue
    apply notReservedProp
    simp [valueIsTrue, reservedWords]
  have notFalse : token.value ≠ "false" := by
    intro valueIsFalse
    apply notReservedProp
    simp [valueIsFalse, reservedWords]
  let nameExpression := ParsedExpr.name token.value token.span
  cases restResult :
      parseExpressionRest fuel depth minimumPrecedence nameExpression tail with
  | error restError =>
      simp [parseExpressionPrefix, kindIsIdentifier, notTrue, notFalse,
        notReservedProp, notTooLong, restResult, nameExpression,
        Bind.bind, Except.bind, Pure.pure, Except.pure,
        sourceTokenKind_beq_eq] at accepted
  | ok restPair =>
      obtain ⟨finalExpression, finalRemaining⟩ := restPair
      have parsed :
          parseExpressionPrefix (fuel + 1) depth minimumPrecedence (token :: tail) =
            .ok (finalExpression, finalRemaining) := by
        simp [parseExpressionPrefix, kindIsIdentifier, notTrue, notFalse,
          notReservedProp, notTooLong, restResult, nameExpression,
          Bind.bind, Except.bind, Pure.pure, Except.pure,
          sourceTokenKind_beq_eq]
      rw [parsed] at accepted
      have pairEquality :
          (finalExpression, finalRemaining) = (expression, remaining) := by
        injection accepted
      have remainingEq : remaining = finalRemaining :=
        (congrArg Prod.snd pairEquality).symm
      subst remaining
      have headSuffix : sourceTokenSuffix tail (token :: tail) := by
        exact ⟨[token], by simp⟩
      have restSuffix' :=
        restSuffix depth minimumPrecedence nameExpression tail
          finalExpression finalRemaining restResult
      exact sourceTokenSuffix_trans headSuffix restSuffix'


/--
The false boolean-literal prefix branch consumes its identifier token,
then inherits suffix preservation from the rest parser.
-/
theorem parseExpressionPrefix_false_success_suffix
    {fuel : Nat}
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (token : SourceToken) (tail : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (isFalse : (token.kind == .identifier && token.value == "false") = true)
    (accepted :
      parseExpressionPrefix (fuel + 1) depth minimumPrecedence (token :: tail) =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining (token :: tail) := by
  have isIdentifierKind : token.kind = .identifier := by
    cases kindMatch : (token.kind == .identifier) with
    | false =>
        simp [kindMatch] at isFalse
    | true =>
        simpa [sourceTokenKind_beq_eq] using kindMatch
  have isFalseValue : token.value = "false" := by
    cases kindMatch : (token.kind == .identifier) with
    | false =>
        simp [kindMatch] at isFalse
    | true =>
        cases valueMatch : (token.value == "false") with
        | false =>
            simp [kindMatch, valueMatch] at isFalse
        | true =>
            simpa using valueMatch
  cases restResult :
      parseExpressionRest fuel depth minimumPrecedence
        (ParsedExpr.boolean false token.span) tail with
  | error restError =>
      simp [parseExpressionPrefix, isIdentifierKind, isFalseValue,
        restResult, Bind.bind, Except.bind, Pure.pure, Except.pure,
        sourceTokenKind_beq_eq] at accepted
  | ok restPair =>
      obtain ⟨finalExpression, finalRemaining⟩ := restPair
      have parsed :
          parseExpressionPrefix (fuel + 1) depth minimumPrecedence
            (token :: tail) = .ok (finalExpression, finalRemaining) := by
        simp [parseExpressionPrefix, isIdentifierKind, isFalseValue,
          restResult, Bind.bind, Except.bind, Pure.pure, Except.pure,
          sourceTokenKind_beq_eq]
      rw [parsed] at accepted
      have pairEquality :
          (finalExpression, finalRemaining) = (expression, remaining) := by
        injection accepted
      have remainingEq : remaining = finalRemaining :=
        (congrArg Prod.snd pairEquality).symm
      subst remaining
      have headSuffix : sourceTokenSuffix tail (token :: tail) := by
        exact ⟨[token], by simp⟩
      have restSuffix' :=
        restSuffix depth minimumPrecedence
          (ParsedExpr.boolean false token.span) tail finalExpression finalRemaining restResult
      exact sourceTokenSuffix_trans headSuffix restSuffix'

/--
For every successful bounded prefix parse, the returned token list is an exact
suffix of the input. The proof covers every prefix form in the grammar.
-/
theorem parseExpressionPrefix_success_suffix
    {fuel : Nat}
    (expressionSuffix :
      ∀ depth minimumPrecedence tokens expression remaining,
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (restSuffix :
      ∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens)
    (depth minimumPrecedence : Nat) (tokens : List SourceToken)
    (expression : ParsedExpr) (remaining : List SourceToken)
    (accepted :
      parseExpressionPrefix (fuel + 1) depth minimumPrecedence tokens =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining tokens := by
  cases tokens with
  | nil =>
      simp [parseExpressionPrefix, sourceParserThrow_eq] at accepted
  | cons token tail =>
      cases token with
      | mk kind value span =>
          cases kind with
          | number =>
              have isNumber :
                  ((SourceToken.mk .number value span).kind == .number) = true := by
                change (SourceTokenKind.number == SourceTokenKind.number) = true
                decide
              exact parseExpressionPrefix_number_success_suffix
                restSuffix depth minimumPrecedence
                (SourceToken.mk .number value span) tail expression remaining
                isNumber accepted
          | symbol =>
              by_cases isMinus : value = "-"
              · cases tail with
                | nil =>
                    simp [parseExpressionPrefix, isMinus, sourceTokenKind_beq_eq,
                      sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
                | cons numberToken numberTail =>
                    cases numberToken with
                    | mk numberKind numberValue numberSpan =>
                        cases numberKind with
                        | number =>
                            have isMinusGuard :
                                ((SourceToken.mk .symbol value span).kind == .symbol &&
                                  (SourceToken.mk .symbol value span).value == "-") = true := by
                              simp [isMinus, sourceTokenKind_beq_eq]
                            have isNumberGuard :
                                ((SourceToken.mk .number numberValue numberSpan).kind == .number) = true := by
                              change (SourceTokenKind.number == SourceTokenKind.number) = true
                              decide
                            exact parseExpressionPrefix_unaryMinus_success_suffix
                              restSuffix depth minimumPrecedence
                              (SourceToken.mk .symbol value span)
                              (SourceToken.mk .number numberValue numberSpan)
                              numberTail expression remaining isMinusGuard isNumberGuard accepted
                        | identifier =>
                            have numberMismatch :
                                (SourceTokenKind.identifier != SourceTokenKind.number) = true := by
                              decide
                            simp [parseExpressionPrefix, isMinus, numberMismatch,
                              sourceTokenKind_beq_eq, sourceTokenKind_bne_eq,
                              sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
                        | symbol =>
                            have numberMismatch :
                                (SourceTokenKind.symbol != SourceTokenKind.number) = true := by
                              decide
                            simp [parseExpressionPrefix, isMinus, numberMismatch,
                              sourceTokenKind_beq_eq, sourceTokenKind_bne_eq,
                              sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
                        | eof =>
                            have numberMismatch :
                                (SourceTokenKind.eof != SourceTokenKind.number) = true := by
                              decide
                            simp [parseExpressionPrefix, isMinus, numberMismatch,
                              sourceTokenKind_beq_eq, sourceTokenKind_bne_eq,
                              sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
              · by_cases isOpen : value = "("
                · have isOpenGuard :
                      ((SourceToken.mk .symbol value span).kind == .symbol &&
                        (SourceToken.mk .symbol value span).value == "(") = true := by
                    simp [isOpen, sourceTokenKind_beq_eq]
                  exact parseExpressionPrefix_parenthesized_success_suffix
                    expressionSuffix restSuffix depth minimumPrecedence
                    (SourceToken.mk .symbol value span) tail expression remaining
                    isOpenGuard accepted
                · simp [parseExpressionPrefix, isMinus, isOpen,
                    sourceTokenKind_beq_eq, sourceParserThrow_eq,
                    Bind.bind, Except.bind] at accepted
          | identifier =>
              by_cases isTrue : value = "true"
              · have isTrueGuard :
                    ((SourceToken.mk .identifier value span).kind == .identifier &&
                      (SourceToken.mk .identifier value span).value == "true") = true := by
                  simp [isTrue, sourceTokenKind_beq_eq]
                exact parseExpressionPrefix_true_success_suffix
                  restSuffix depth minimumPrecedence
                  (SourceToken.mk .identifier value span) tail expression remaining
                  isTrueGuard accepted
              · by_cases isFalse : value = "false"
                · have isFalseGuard :
                      ((SourceToken.mk .identifier value span).kind == .identifier &&
                        (SourceToken.mk .identifier value span).value == "false") = true := by
                    simp [isFalse, sourceTokenKind_beq_eq]
                  exact parseExpressionPrefix_false_success_suffix
                    restSuffix depth minimumPrecedence
                    (SourceToken.mk .identifier value span) tail expression remaining
                    isFalseGuard accepted
                · cases reservedResult : reservedWords.contains value with
                  | true =>
                      have isReserved : value ∈ reservedWords :=
                        (List.contains_iff_mem).1 reservedResult
                      simp [parseExpressionPrefix, isTrue, isFalse, isReserved,
                        sourceTokenKind_beq_eq, sourceParserThrow_eq,
                        Bind.bind, Except.bind] at accepted
                  | false =>
                      by_cases tooLong : 128 < value.toList.length
                      · have notReserved : ¬ value ∈ reservedWords := by
                          intro h
                          have containsTrue : reservedWords.contains value = true :=
                            (List.contains_iff_mem).2 h
                          rw [containsTrue] at reservedResult
                          contradiction
                        simp [parseExpressionPrefix, isTrue, isFalse, notReserved,
                          tooLong, sourceTokenKind_beq_eq, sourceParserThrow_eq,
                          Bind.bind, Except.bind] at accepted
                      · have isIdentifierGuard :
                            ((SourceToken.mk .identifier value span).kind == .identifier) = true := by
                          simp [sourceTokenKind_beq_eq]
                        exact parseExpressionPrefix_name_success_suffix
                          restSuffix depth minimumPrecedence
                          (SourceToken.mk .identifier value span) tail expression remaining
                          isIdentifierGuard reservedResult tooLong accepted
          | eof =>
              simp [parseExpressionPrefix, sourceTokenKind_beq_eq,
                sourceParserThrow_eq, Bind.bind, Except.bind] at accepted




/--
A bounded expression parse, including its prefix and rest workers, preserves
the exact unconsumed source-token suffix on every successful result.
-/
private theorem expressionParsers_success_suffix :
    ∀ (fuel : Nat),
      (∀ (depth minimumPrecedence : Nat) (tokens : List SourceToken)
          (expression : ParsedExpr) (remaining : List SourceToken),
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens) ∧
      (∀ (depth minimumPrecedence : Nat) (tokens : List SourceToken)
          (expression : ParsedExpr) (remaining : List SourceToken),
        parseExpressionPrefix fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens) ∧
      (∀ (depth minimumPrecedence : Nat) (left : ParsedExpr)
          (tokens : List SourceToken) (expression : ParsedExpr)
          (remaining : List SourceToken),
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens) := by
  intro fuel
  induction fuel with
  | zero =>
      refine ⟨?_, ?_, ?_⟩
      · intro depth minimumPrecedence tokens expression remaining accepted
        simp [parseExpression, sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
      · intro depth minimumPrecedence tokens expression remaining accepted
        simp [parseExpressionPrefix, sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
      · intro depth minimumPrecedence left tokens expression remaining accepted
        simp [parseExpressionRest, sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
  | succ fuel ih =>
      rcases ih with ⟨ihExpression, ihPrefix, ihRest⟩
      refine ⟨?_, ?_, ?_⟩
      · intro depth minimumPrecedence tokens expression remaining accepted
        by_cases tooDeep : depth > 128
        · simp [parseExpression, tooDeep, Bind.bind, Except.bind] at accepted
        · cases lambdaResult : expectKeyword tokens "lambda" with
          | error lambdaError =>
              cases letResult : expectKeyword tokens "let" with
              | error letError =>
                  have parserEq :
                      parseExpression (Nat.succ fuel) depth minimumPrecedence tokens =
                        parseExpressionPrefix fuel depth minimumPrecedence tokens := by
                    simp [parseExpression, tooDeep, lambdaResult, letResult]
                  rw [parserEq] at accepted
                  exact ihPrefix depth minimumPrecedence tokens expression remaining accepted
              | ok letPair =>
                  obtain ⟨start, afterLet⟩ := letPair
                  cases nameResult : parseIdentifier afterLet with
                  | error nameError =>
                      simp [parseExpression, tooDeep, lambdaResult, letResult,
                        nameResult, Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
                  | ok nameTriple =>
                      obtain ⟨name, nameSpan, afterName⟩ := nameTriple
                      cases colonResult : expectSymbol afterName ":" with
                      | error colonError =>
                          simp [parseExpression, tooDeep, lambdaResult, letResult,
                            nameResult, colonResult, Bind.bind, Except.bind,
                            Pure.pure, Except.pure] at accepted
                      | ok colonPair =>
                          obtain ⟨colon, afterColon⟩ := colonPair
                          cases typeResult : parseSourceType 128 1 afterColon with
                          | error typeError =>
                              simp [parseExpression, tooDeep, lambdaResult, letResult,
                                nameResult, colonResult, typeResult, Bind.bind,
                                Except.bind, Pure.pure, Except.pure] at accepted
                          | ok typePair =>
                              obtain ⟨declaredType, afterType⟩ := typePair
                              cases equalsResult : expectSymbol afterType "=" with
                              | error equalsError =>
                                  simp [parseExpression, tooDeep, lambdaResult, letResult,
                                    nameResult, colonResult, typeResult, equalsResult,
                                    Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
                              | ok equalsPair =>
                                  obtain ⟨equals, afterEquals⟩ := equalsPair
                                  cases valueResult :
                                      parseExpression fuel (depth + 1) 0 afterEquals with
                                  | error valueError =>
                                      simp [parseExpression, tooDeep, lambdaResult, letResult,
                                        nameResult, colonResult, typeResult, equalsResult,
                                        valueResult, Bind.bind, Except.bind,
                                        Pure.pure, Except.pure] at accepted
                                  | ok valuePair =>
                                      obtain ⟨value, afterValue⟩ := valuePair
                                      cases inResult : expectKeyword afterValue "in" with
                                      | error inError =>
                                          simp [parseExpression, tooDeep, lambdaResult, letResult,
                                            nameResult, colonResult, typeResult, equalsResult,
                                            valueResult, inResult, Bind.bind, Except.bind,
                                            Pure.pure, Except.pure] at accepted
                                      | ok inPair =>
                                          obtain ⟨inToken, afterIn⟩ := inPair
                                          cases bodyResult :
                                              parseExpression fuel (depth + 1) 0 afterIn with
                                          | error bodyError =>
                                              simp [parseExpression, tooDeep, lambdaResult, letResult,
                                                nameResult, colonResult, typeResult, equalsResult,
                                                valueResult, inResult, bodyResult, Bind.bind,
                                                Except.bind, Pure.pure, Except.pure] at accepted
                                          | ok bodyPair =>
                                              obtain ⟨body, afterBody⟩ := bodyPair
                                              let letExpression :=
                                                ParsedExpr.localLet name declaredType value body
                                                  (coverSpan start.span (parsedExprSpan body))
                                              cases restResult :
                                                  parseExpressionRest fuel depth minimumPrecedence
                                                    letExpression afterBody with
                                              | error restError =>
                                                  simp [parseExpression, tooDeep, lambdaResult,
                                                    letResult, nameResult, colonResult, typeResult,
                                                    equalsResult, valueResult, inResult, bodyResult,
                                                    restResult, letExpression, Bind.bind,
                                                    Except.bind, Pure.pure, Except.pure] at accepted
                                              | ok restPair =>
                                                  obtain ⟨finalExpression, finalRemaining⟩ := restPair
                                                  have parserEq :
                                                      parseExpression (Nat.succ fuel) depth
                                                        minimumPrecedence tokens =
                                                        .ok (finalExpression, finalRemaining) := by
                                                    simp [parseExpression, tooDeep, lambdaResult,
                                                      letResult, nameResult, colonResult, typeResult,
                                                      equalsResult, valueResult, inResult, bodyResult,
                                                      restResult, letExpression, Bind.bind,
                                                      Except.bind, Pure.pure, Except.pure]
                                                  rw [parserEq] at accepted
                                                  have pairEquality :
                                                      (finalExpression, finalRemaining) =
                                                        (expression, remaining) := by
                                                    injection accepted
                                                  have suffix :=
                                                    parseExpressionLet_success_suffix
                                                      ihExpression ihRest letResult nameResult
                                                      colonResult typeResult equalsResult valueResult
                                                      inResult bodyResult restResult
                                                  have remainingEquality :
                                                      remaining = finalRemaining :=
                                                    (congrArg Prod.snd pairEquality).symm
                                                  subst remaining
                                                  exact suffix
          | ok lambdaPair =>
              obtain ⟨start, afterLambda⟩ := lambdaPair
              cases parameterResult : parseIdentifier afterLambda with
              | error parameterError =>
                  simp [parseExpression, tooDeep, lambdaResult, parameterResult,
                    Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
              | ok parameterTriple =>
                  obtain ⟨parameter, parameterSpan, afterParameter⟩ := parameterTriple
                  cases colonResult : expectSymbol afterParameter ":" with
                  | error colonError =>
                      simp [parseExpression, tooDeep, lambdaResult, parameterResult,
                        colonResult, Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
                  | ok colonPair =>
                      obtain ⟨colon, afterColon⟩ := colonPair
                      cases typeResult : parseSourceType 128 1 afterColon with
                      | error typeError =>
                          simp [parseExpression, tooDeep, lambdaResult, parameterResult,
                            colonResult, typeResult, Bind.bind, Except.bind,
                            Pure.pure, Except.pure] at accepted
                      | ok typePair =>
                          obtain ⟨domain, afterType⟩ := typePair
                          cases arrowResult : expectSymbol afterType "=>" with
                          | error arrowError =>
                              simp [parseExpression, tooDeep, lambdaResult, parameterResult,
                                colonResult, typeResult, arrowResult, Bind.bind, Except.bind,
                                Pure.pure, Except.pure] at accepted
                          | ok arrowPair =>
                              obtain ⟨arrow, afterArrow⟩ := arrowPair
                              cases bodyResult :
                                  parseExpression fuel (depth + 1) 0 afterArrow with
                              | error bodyError =>
                                  simp [parseExpression, tooDeep, lambdaResult, parameterResult,
                                    colonResult, typeResult, arrowResult, bodyResult,
                                    Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
                              | ok bodyPair =>
                                  obtain ⟨body, afterBody⟩ := bodyPair
                                  let lambdaExpression :=
                                    ParsedExpr.lambda parameter domain body
                                      (coverSpan start.span (parsedExprSpan body))
                                  cases restResult :
                                      parseExpressionRest fuel depth minimumPrecedence
                                        lambdaExpression afterBody with
                                  | error restError =>
                                      simp [parseExpression, tooDeep, lambdaResult,
                                        parameterResult, colonResult, typeResult, arrowResult,
                                        bodyResult, restResult, lambdaExpression, Bind.bind,
                                        Except.bind, Pure.pure, Except.pure] at accepted
                                  | ok restPair =>
                                      obtain ⟨finalExpression, finalRemaining⟩ := restPair
                                      have parserEq :
                                          parseExpression (Nat.succ fuel) depth
                                            minimumPrecedence tokens =
                                            .ok (finalExpression, finalRemaining) := by
                                        simp [parseExpression, tooDeep, lambdaResult,
                                          parameterResult, colonResult, typeResult, arrowResult,
                                          bodyResult, restResult, lambdaExpression, Bind.bind,
                                          Except.bind, Pure.pure, Except.pure]
                                      rw [parserEq] at accepted
                                      have pairEquality :
                                          (finalExpression, finalRemaining) =
                                            (expression, remaining) := by
                                        injection accepted
                                      have suffix :=
                                        parseExpressionLambda_success_suffix
                                          ihExpression ihRest lambdaResult parameterResult
                                          colonResult typeResult arrowResult bodyResult restResult
                                      have remainingEquality :
                                          remaining = finalRemaining :=
                                        (congrArg Prod.snd pairEquality).symm
                                      subst remaining
                                      exact suffix
      · intro depth minimumPrecedence tokens expression remaining accepted
        exact parseExpressionPrefix_success_suffix
          ihExpression ihRest depth minimumPrecedence tokens expression remaining accepted
      · intro depth minimumPrecedence left tokens expression remaining accepted
        exact parseExpressionRest_success_suffix
          ihExpression ihRest depth minimumPrecedence left tokens expression remaining accepted

/-- A successful complete expression parse leaves an exact suffix. -/
theorem parseExpression_success_suffix
    {fuel depth minimumPrecedence : Nat}
    {tokens : List SourceToken} {expression : ParsedExpr}
    {remaining : List SourceToken}
    (accepted :
      parseExpression fuel depth minimumPrecedence tokens =
        .ok (expression, remaining)) :
    sourceTokenSuffix remaining tokens := by
  exact (expressionParsers_success_suffix fuel).1
    depth minimumPrecedence tokens expression remaining accepted

/--
Validate the structural AST depth independently of parser recursion depth.
This matches Python's post-parse iterative walk, which catches long
left-associative chains that do not require deep recursive descent.
-/
private def validateParsedExprDepthFuel :
    Nat → List (ParsedExpr × Nat) → Except SourceParserError Unit
  | _, [] => .ok ()
  | 0, (expression, _) :: _ =>
      .error (parserError "E_PARSE_DEPTH" (parsedExprSpan expression))
  | Nat.succ fuel, (expression, depth) :: pending =>
      if depth > 128 then
        .error (parserError "E_PARSE_DEPTH" (parsedExprSpan expression))
      else
        let nextDepth := depth + 1
        let nextPending :=
          match expression with
          | .number _ _ => pending
          | .boolean _ _ => pending
          | .name _ _ => pending
          | .binary _ left right _ =>
              (right, nextDepth) :: (left, nextDepth) :: pending
          | .call function argument _ =>
              (argument, nextDepth) :: (function, nextDepth) :: pending
          | .lambda _ _ body _ => (body, nextDepth) :: pending
          | .localLet _ _ value body _ =>
              (body, nextDepth) :: (value, nextDepth) :: pending
        validateParsedExprDepthFuel fuel nextPending

private def validateParsedExprDepth (expression : ParsedExpr) (fuel : Nat) :
    Except SourceParserError Unit :=
  validateParsedExprDepthFuel fuel [(expression, 1)]

private def lexErrorToParserError (sourceName : String)
    (error : SourceLexError) : SourceParserError :=
  match error with
  | .sourceTooLarge span => parserError "E_SOURCE_SIZE" span
  | .tokenLimit => parserError "E_TOKEN_LIMIT" (emptySpan sourceName)
  | .unexpectedCharacter span _ => parserError "E_UNEXPECTED_CHARACTER" span
  | .fuelExhausted => parserError "E_INTERNAL_LEXER_FUEL" (emptySpan sourceName)

/-- Parse one complete source expression, requiring EOF after the expression. -/
def parseExpressionSource (source : String) (sourceName : String := "<source>") :
    Except SourceParserError ParsedExpr := do
  let tokens ←
    match lexSource source sourceName with
    | .ok tokens => pure tokens
    | .error error => throw (lexErrorToParserError sourceName error)
  let (expression, remaining) ←
    parseExpression (tokens.length * 4 + 1) 1 0 tokens
  match remaining with
  | [eof] =>
      if eof.kind == .eof then
        validateParsedExprDepth expression (tokens.length + 1)
        pure expression
      else throw (parserError "E_UNEXPECTED_TOKEN" eof.span)
  | token :: _ => throw (parserError "E_UNEXPECTED_TOKEN" token.span)
  | [] => throw (parserError "E_INTERNAL_MISSING_EOF" (emptySpan sourceName))

/-- Parse one complete source type, requiring EOF after the type. -/
def parseTypeSource (source : String) (sourceName : String := "<source>") :
    Except SourceParserError SourceType := do
  let tokens ←
    match lexSource source sourceName with
    | .ok tokens => pure tokens
    | .error error => throw (lexErrorToParserError sourceName error)
  let (sourceType, remaining) ← parseSourceType 129 1 tokens
  match remaining with
  | [eof] =>
      if eof.kind == .eof then pure sourceType
      else throw (parserError "E_UNEXPECTED_TOKEN" eof.span)
  | token :: _ => throw (parserError "E_UNEXPECTED_TOKEN" token.span)
  | [] => throw (parserError "E_INTERNAL_MISSING_EOF" (emptySpan sourceName))


/-- One import in the unresolved, source-spelling module AST. -/
structure ParsedImport where
  moduleName : String
  span : SourceLexSpan
  deriving Repr, BEq, DecidableEq

/-- One declaration before namespace resolution. -/
inductive ParsedDeclaration where
  | value : String → SourceType → ParsedExpr → SourceLexSpan → ParsedDeclaration
  | function : String → String → SourceType → SourceType → ParsedExpr →
      SourceLexSpan → ParsedDeclaration
  deriving Repr, BEq, DecidableEq

/-- Complete module AST before name resolution. -/
structure ParsedModule where
  name : String
  imports : List ParsedImport
  declarations : List ParsedDeclaration
  runExpression : Option ParsedExpr
  span : SourceLexSpan
  deriving Repr, BEq, DecidableEq

private def matchKeyword (tokens : List SourceToken) (value : String) :
    Option (SourceToken × List SourceToken) :=
  match tokens with
  | token :: rest =>
      if token.kind == .identifier && token.value == value then
        some (token, rest)
      else none
  | [] => none

private def matchSymbol (tokens : List SourceToken) (value : String) :
    Option (SourceToken × List SourceToken) :=
  match tokens with
  | token :: rest =>
      if token.kind == .symbol && token.value == value then
        some (token, rest)
      else none
  | [] => none

private def parseModulePathRest (fuel : Nat) (parts : List String)
    (lastSpan : SourceLexSpan) (tokens : List SourceToken) :
    Except SourceParserError (String × SourceLexSpan × List SourceToken) := do
  match fuel with
  | 0 => throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
  | Nat.succ remainingFuel =>
      match matchSymbol tokens "." with
      | none => pure (String.intercalate "." parts, lastSpan, tokens)
      | some (_, afterDot) =>
          let (part, partSpan, remaining) ← parseIdentifier afterDot
          parseModulePathRest remainingFuel (parts ++ [part]) partSpan remaining

/-- Parse a dotted module name using the same identifier rules as declarations. -/
def parseModulePath (fuel : Nat) (tokens : List SourceToken) :
    Except SourceParserError (String × SourceLexSpan × List SourceToken) := do
  let (first, firstSpan, remaining) ← parseIdentifier tokens
  parseModulePathRest fuel [first] firstSpan remaining

/-- A successful symbol lookup consumes the matching head token. -/
theorem matchSymbol_success_suffix
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : matchSymbol tokens value = some (token, remaining)) :
    sourceTokenSuffix remaining tokens := by
  cases tokens with
  | nil =>
      simp [matchSymbol] at accepted
  | cons head tail =>
      by_cases isMatch :
          (head.kind == .symbol && head.value == value) = true
      · have parsed :
            matchSymbol (head :: tail) value = some (head, tail) := by
          simp [matchSymbol, isMatch]
        rw [parsed] at accepted
        have pairEquality : (head, tail) = (token, remaining) := by
          injection accepted
        have remainingEquality : remaining = tail :=
          (congrArg Prod.snd pairEquality).symm
        subst remaining
        exact ⟨[head], by simp⟩
      · simp [matchSymbol, isMatch] at accepted

/--
Every successful dotted-path suffix parse leaves an exact suffix of the
input token list. Each separator and identifier pair is consumed before
recursion.
-/
theorem parseModulePathRest_success_suffix :
    ∀ (fuel : Nat) (parts : List String) (lastSpan : SourceLexSpan)
      (tokens : List SourceToken) (moduleName : String)
      (span : SourceLexSpan) (remaining : List SourceToken),
      parseModulePathRest fuel parts lastSpan tokens =
        .ok (moduleName, span, remaining) →
      sourceTokenSuffix remaining tokens := by
  intro fuel
  induction fuel with
  | zero =>
      intro parts lastSpan tokens moduleName span remaining accepted
      simp [parseModulePathRest, sourceParserThrow_eq] at accepted
  | succ fuel ih =>
      intro parts lastSpan tokens moduleName span remaining accepted
      cases dotResult : matchSymbol tokens "." with
      | none =>
          have parsed :
              parseModulePathRest (Nat.succ fuel) parts lastSpan tokens =
                .ok (String.intercalate "." parts, lastSpan, tokens) := by
            simp [parseModulePathRest, dotResult, Pure.pure, Except.pure]
          rw [parsed] at accepted
          have resultEquality :
              (String.intercalate "." parts, lastSpan, tokens) =
                (moduleName, span, remaining) := by
            injection accepted
          have remainingEquality : remaining = tokens :=
            (congrArg (fun result : String × SourceLexSpan × List SourceToken =>
              result.2.2) resultEquality).symm
          subst remaining
          exact ⟨[], by simp⟩
      | some dotPair =>
          obtain ⟨dotToken, afterDot⟩ := dotPair
          cases partResult : parseIdentifier afterDot with
          | error partError =>
              simp [parseModulePathRest, dotResult, partResult,
                Bind.bind, Except.bind] at accepted
          | ok partTriple =>
              obtain ⟨part, partSpan, afterPart⟩ := partTriple
              cases recursiveResult :
                  parseModulePathRest fuel (parts ++ [part]) partSpan afterPart with
              | error recursiveError =>
                  simp [parseModulePathRest, dotResult, partResult, recursiveResult,
                    Bind.bind, Except.bind] at accepted
              | ok recursiveTriple =>
                  obtain ⟨recursiveName, recursiveSpan, recursiveRemaining⟩ :=
                    recursiveTriple
                  have parsed :
                      parseModulePathRest (Nat.succ fuel) parts lastSpan tokens =
                        .ok (recursiveName, recursiveSpan, recursiveRemaining) := by
                    simp [parseModulePathRest, dotResult, partResult, recursiveResult,
                      Bind.bind, Except.bind, Pure.pure, Except.pure]
                  rw [parsed] at accepted
                  have resultEquality :
                      (recursiveName, recursiveSpan, recursiveRemaining) =
                        (moduleName, span, remaining) := by
                    injection accepted
                  have remainingEquality : remaining = recursiveRemaining :=
                    (congrArg (fun result : String × SourceLexSpan × List SourceToken =>
                      result.2.2) resultEquality).symm
                  subst remaining
                  have dotSuffix := matchSymbol_success_suffix dotResult
                  have partSuffix := parseIdentifier_success_suffix partResult
                  have recursiveSuffix :=
                    ih (parts ++ [part]) partSpan afterPart
                      recursiveName recursiveSpan recursiveRemaining recursiveResult
                  exact sourceTokenSuffix_trans dotSuffix
                    (sourceTokenSuffix_trans partSuffix recursiveSuffix)

/-- A successful dotted module-path parse leaves an exact token suffix. -/
theorem parseModulePath_success_suffix :
    ∀ (fuel : Nat) (tokens : List SourceToken) (moduleName : String)
      (span : SourceLexSpan) (remaining : List SourceToken),
      parseModulePath fuel tokens = .ok (moduleName, span, remaining) →
      sourceTokenSuffix remaining tokens := by
  intro fuel tokens moduleName span remaining accepted
  cases firstResult : parseIdentifier tokens with
  | error firstError =>
      simp [parseModulePath, firstResult, Bind.bind, Except.bind] at accepted
  | ok firstTriple =>
      obtain ⟨first, firstSpan, afterFirst⟩ := firstTriple
      cases restResult :
          parseModulePathRest fuel [first] firstSpan afterFirst with
      | error restError =>
          simp [parseModulePath, firstResult, restResult, Bind.bind, Except.bind] at accepted
      | ok restTriple =>
          have parsed :
              parseModulePath fuel tokens = .ok restTriple := by
            simp [parseModulePath, firstResult, restResult, Bind.bind, Except.bind]
          rw [parsed] at accepted
          obtain ⟨restName, restSpan, restRemaining⟩ := restTriple
          have resultEquality :
              (restName, restSpan, restRemaining) = (moduleName, span, remaining) := by
            injection accepted
          have remainingEquality : remaining = restRemaining :=
            (congrArg (fun result : String × SourceLexSpan × List SourceToken =>
              result.2.2) resultEquality).symm
          subst remaining
          have firstSuffix := parseIdentifier_success_suffix firstResult
          have restSuffix := parseModulePathRest_success_suffix
            fuel [first] firstSpan afterFirst restName restSpan restRemaining restResult
          exact sourceTokenSuffix_trans firstSuffix restSuffix

/-- Token kind and spelling, deliberately ignoring source coordinates. -/
private def sourceTokenShapes (tokens : List SourceToken) :
    List (SourceTokenKind × String) :=
  tokens.map fun token => (token.kind, token.value)

/-- A successful identifier parse gives the exact head-token shape. -/
private theorem parseIdentifier_success_tokenShapes
    {tokens : List SourceToken} {name : String}
    {span : SourceLexSpan} {remaining : List SourceToken}
    (accepted : parseIdentifier tokens = .ok (name, span, remaining)) :
    sourceTokenShapes tokens =
      (SourceTokenKind.identifier, name) :: sourceTokenShapes remaining := by
  obtain ⟨token, tokensEq, kindEq, valueEq, spanEq⟩ :=
    parseIdentifier_success_shape accepted
  subst tokens
  simp [sourceTokenShapes, kindEq, valueEq, spanEq]

/-- Tokens consumed after a module-path component: dot and identifier pairs. -/
private def modulePathSuffixShapes : List String → List (SourceTokenKind × String)
  | [] => []
  | part :: rest =>
      (SourceTokenKind.symbol, ".") ::
        (SourceTokenKind.identifier, part) :: modulePathSuffixShapes rest

/-- Complete token shape for a nonempty dotted module path. -/
private def modulePathShapes : List String → List (SourceTokenKind × String)
  | [] => []
  | first :: rest =>
      (SourceTokenKind.identifier, first) :: modulePathSuffixShapes rest

/-- A successful keyword lookup consumes the matching head token. -/
private theorem matchKeyword_success_suffix
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : matchKeyword tokens value = some (token, remaining)) :
    sourceTokenSuffix remaining tokens := by
  cases tokens with
  | nil =>
      simp [matchKeyword] at accepted
  | cons head tail =>
      by_cases isMatch :
          (head.kind == .identifier && head.value == value) = true
      · have parsed :
            matchKeyword (head :: tail) value = some (head, tail) := by
          simp [matchKeyword, isMatch]
        rw [parsed] at accepted
        have pairEquality : (head, tail) = (token, remaining) := by
          injection accepted
        have remainingEquality : remaining = tail :=
          (congrArg Prod.snd pairEquality).symm
        subst remaining
        exact ⟨[head], by simp⟩
      · simp [matchKeyword, isMatch] at accepted

/-- A successful keyword check consumes the matching identifier token. -/
private theorem matchKeyword_success_shapes
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : matchKeyword tokens value = some (token, remaining)) :
    sourceTokenShapes tokens =
      (SourceTokenKind.identifier, value) :: sourceTokenShapes remaining := by
  cases tokens with
  | nil =>
      simp [matchKeyword] at accepted
  | cons head tail =>
      cases head with
      | mk kind headValue headSpan =>
          cases kind with
          | number =>
              have hKind :
                  (SourceTokenKind.number == SourceTokenKind.identifier) = false := by
                decide
              simp [matchKeyword, hKind] at accepted
          | symbol =>
              have hKind :
                  (SourceTokenKind.symbol == SourceTokenKind.identifier) = false := by
                decide
              simp [matchKeyword, hKind] at accepted
          | eof =>
              have hKind :
                  (SourceTokenKind.eof == SourceTokenKind.identifier) = false := by
                decide
              simp [matchKeyword, hKind] at accepted
          | identifier =>
              have hKind :
                  (SourceTokenKind.identifier == SourceTokenKind.identifier) = true := by
                decide
              cases hValue : (headValue == value) with
              | false =>
                  simp [matchKeyword, hKind, hValue] at accepted
              | true =>
                  have parsed :
                      matchKeyword
                        (SourceToken.mk .identifier headValue headSpan :: tail) value =
                          some (SourceToken.mk .identifier headValue headSpan, tail) := by
                    simp [matchKeyword, hKind, hValue]
                  rw [parsed] at accepted
                  have pairEquality :
                      (SourceToken.mk .identifier headValue headSpan, tail) =
                        (token, remaining) := by
                    injection accepted
                  cases pairEquality
                  have valueEquality : headValue = value := by
                    simpa using hValue
                  simp [sourceTokenShapes, valueEquality]

/-- A successful punctuation check consumes the matching symbol token. -/
private theorem expectSymbol_success_shapes
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : expectSymbol tokens value = .ok (token, remaining)) :
    sourceTokenShapes tokens =
      (SourceTokenKind.symbol, value) :: sourceTokenShapes remaining := by
  cases tokens with
  | nil =>
      simp [expectSymbol] at accepted
  | cons head tail =>
      cases head with
      | mk kind headValue headSpan =>
          cases kind with
          | identifier =>
              have hKind :
                  (SourceTokenKind.identifier == SourceTokenKind.symbol) = false := by
                decide
              simp [expectSymbol, hKind] at accepted
          | number =>
              have hKind :
                  (SourceTokenKind.number == SourceTokenKind.symbol) = false := by
                decide
              simp [expectSymbol, hKind] at accepted
          | eof =>
              have hKind :
                  (SourceTokenKind.eof == SourceTokenKind.symbol) = false := by
                decide
              simp [expectSymbol, hKind] at accepted
          | symbol =>
              have hKind :
                  (SourceTokenKind.symbol == SourceTokenKind.symbol) = true := by
                decide
              cases hValue : (headValue == value) with
              | false =>
                  simp [expectSymbol, hKind, hValue] at accepted
              | true =>
                  have parsed :
                      expectSymbol
                        (SourceToken.mk .symbol headValue headSpan :: tail) value =
                          .ok (SourceToken.mk .symbol headValue headSpan, tail) := by
                    simp [expectSymbol, hKind, hValue, Pure.pure, Except.pure]
                  rw [parsed] at accepted
                  have pairEquality :
                      (SourceToken.mk .symbol headValue headSpan, tail) =
                        (token, remaining) := by
                    injection accepted
                  cases pairEquality
                  have valueEquality : headValue = value := by
                    simpa using hValue
                  simp [sourceTokenShapes, valueEquality]

/-- A successful dotted-path separator check consumes the requested symbol. -/
private theorem matchSymbol_success_shapes
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : matchSymbol tokens value = some (token, remaining)) :
    sourceTokenShapes tokens =
      (SourceTokenKind.symbol, value) :: sourceTokenShapes remaining := by
  cases tokens with
  | nil =>
      simp [matchSymbol] at accepted
  | cons head tail =>
      cases head with
      | mk kind headValue headSpan =>
          cases kind with
          | identifier =>
              have hKind :
                  (SourceTokenKind.identifier == SourceTokenKind.symbol) = false := by
                decide
              simp [matchSymbol, hKind] at accepted
          | number =>
              have hKind :
                  (SourceTokenKind.number == SourceTokenKind.symbol) = false := by
                decide
              simp [matchSymbol, hKind] at accepted
          | eof =>
              have hKind :
                  (SourceTokenKind.eof == SourceTokenKind.symbol) = false := by
                decide
              simp [matchSymbol, hKind] at accepted
          | symbol =>
              have hKind :
                  (SourceTokenKind.symbol == SourceTokenKind.symbol) = true := by
                decide
              cases hValue : (headValue == value) with
              | false =>
                  simp [matchSymbol, hKind, hValue] at accepted
              | true =>
                  have parsed :
                      matchSymbol
                        (SourceToken.mk .symbol headValue headSpan :: tail) value =
                          some (SourceToken.mk .symbol headValue headSpan, tail) := by
                    simp [matchSymbol, hKind, hValue]
                  rw [parsed] at accepted
                  have pairEquality :
                      (SourceToken.mk .symbol headValue headSpan, tail) =
                        (token, remaining) := by
                    injection accepted
                  cases pairEquality
                  have valueEquality : headValue = value := by
                    simpa using hValue
                  simp [sourceTokenShapes, valueEquality]

/--
Every successful suffix parse consumes exactly a sequence of dotted
identifier components and leaves the unconsumed suffix unchanged.
-/
theorem parseModulePathRest_success_shapes :
    ∀ (fuel : Nat) (parts : List String) (lastSpan : SourceLexSpan)
      (tokens : List SourceToken) (moduleName : String)
      (span : SourceLexSpan) (remaining : List SourceToken),
      parseModulePathRest fuel parts lastSpan tokens =
        .ok (moduleName, span, remaining) →
      ∃ extraParts : List String,
        moduleName = String.intercalate "." (parts ++ extraParts) ∧
        sourceTokenShapes tokens =
          modulePathSuffixShapes extraParts ++ sourceTokenShapes remaining := by
  intro fuel
  induction fuel with
  | zero =>
      intro parts lastSpan tokens moduleName span remaining accepted
      simp [parseModulePathRest, sourceParserThrow_eq] at accepted
  | succ fuel ih =>
      intro parts lastSpan tokens moduleName span remaining accepted
      cases dotResult : matchSymbol tokens "." with
      | none =>
          have parsed :
              parseModulePathRest (Nat.succ fuel) parts lastSpan tokens =
                .ok (String.intercalate "." parts, lastSpan, tokens) := by
            simp [parseModulePathRest, dotResult, Pure.pure, Except.pure]
          rw [parsed] at accepted
          have tupleEquality :
              (String.intercalate "." parts, lastSpan, tokens) =
                (moduleName, span, remaining) := by
            injection accepted
          cases tupleEquality
          exact ⟨[], by simp, by simp [modulePathSuffixShapes, sourceTokenShapes]⟩
      | some dotPair =>
          obtain ⟨dotToken, afterDot⟩ := dotPair
          cases partResult : parseIdentifier afterDot with
          | error error =>
              simp [parseModulePathRest, dotResult, partResult,
                Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
          | ok partTriple =>
              obtain ⟨part, partSpan, afterPart⟩ := partTriple
              cases recursiveResult :
                  parseModulePathRest fuel (parts ++ [part]) partSpan afterPart with
              | error error =>
                  simp [parseModulePathRest, dotResult, partResult, recursiveResult,
                    Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
              | ok recursiveTriple =>
                  obtain ⟨recursiveName, recursiveSpan, recursiveRemaining⟩ :=
                    recursiveTriple
                  have parsed :
                      parseModulePathRest (Nat.succ fuel) parts lastSpan tokens =
                        .ok (recursiveName, recursiveSpan, recursiveRemaining) := by
                    simp [parseModulePathRest, dotResult, partResult, recursiveResult,
                      Bind.bind, Except.bind, Pure.pure, Except.pure]
                  rw [parsed] at accepted
                  have tupleEquality :
                      (recursiveName, recursiveSpan, recursiveRemaining) =
                        (moduleName, span, remaining) := by
                    injection accepted
                  cases tupleEquality
                  have dotShapes := matchSymbol_success_shapes dotResult
                  have partShapes := parseIdentifier_success_tokenShapes partResult
                  obtain ⟨restParts, nameEquality, restShapes⟩ :=
                    ih (parts := parts ++ [part]) (lastSpan := partSpan)
                      (tokens := afterPart) (moduleName := moduleName)
                      (span := span) (remaining := remaining) recursiveResult
                  refine ⟨part :: restParts, ?_, ?_⟩
                  · simpa [List.append_assoc] using nameEquality
                  · calc
                      sourceTokenShapes tokens =
                          (SourceTokenKind.symbol, ".") :: sourceTokenShapes afterDot :=
                        dotShapes
                      _ = (SourceTokenKind.symbol, ".") ::
                          (SourceTokenKind.identifier, part) ::
                            sourceTokenShapes afterPart := by
                              rw [partShapes]
                      _ = modulePathSuffixShapes (part :: restParts) ++
                            sourceTokenShapes remaining := by
                              rw [restShapes]
                              simp [modulePathSuffixShapes, List.append_assoc]

/--
A successful module-path parse consumes a nonempty dotted sequence of
identifier tokens and leaves the exact unconsumed suffix unchanged.
-/
theorem parseModulePath_success_shapes :
    ∀ (fuel : Nat) (tokens : List SourceToken) (moduleName : String)
      (span : SourceLexSpan) (remaining : List SourceToken),
      parseModulePath fuel tokens = .ok (moduleName, span, remaining) →
      ∃ parts : List String,
        parts ≠ [] ∧
        moduleName = String.intercalate "." parts ∧
        sourceTokenShapes tokens =
          modulePathShapes parts ++ sourceTokenShapes remaining := by
  intro fuel tokens moduleName span remaining accepted
  cases firstResult : parseIdentifier tokens with
  | error error =>
      simp [parseModulePath, firstResult, Bind.bind, Except.bind,
        Pure.pure, Except.pure] at accepted
  | ok firstTriple =>
      obtain ⟨first, firstSpan, afterFirst⟩ := firstTriple
      cases restResult :
          parseModulePathRest fuel [first] firstSpan afterFirst with
      | error error =>
          simp [parseModulePath, firstResult, restResult,
            Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
      | ok restTriple =>
          obtain ⟨restName, restSpan, restRemaining⟩ := restTriple
          have parsed :
              parseModulePath fuel tokens = .ok (restName, restSpan, restRemaining) := by
            simp [parseModulePath, firstResult, restResult,
              Bind.bind, Except.bind, Pure.pure, Except.pure]
          rw [parsed] at accepted
          have tupleEquality :
              (restName, restSpan, restRemaining) = (moduleName, span, remaining) := by
            injection accepted
          cases tupleEquality
          have firstShapes := parseIdentifier_success_tokenShapes firstResult
          obtain ⟨extraParts, nameEquality, suffixShapes⟩ :=
            parseModulePathRest_success_shapes
              (fuel := fuel) (parts := [first]) (lastSpan := firstSpan)
              (tokens := afterFirst) (moduleName := moduleName)
              (span := span) (remaining := remaining) restResult
          refine ⟨first :: extraParts, by simp, ?_, ?_⟩
          · simpa using nameEquality
          · calc
              sourceTokenShapes tokens =
                  (SourceTokenKind.identifier, first) :: sourceTokenShapes afterFirst :=
                firstShapes
              _ = (SourceTokenKind.identifier, first) ::
                    (modulePathSuffixShapes extraParts ++ sourceTokenShapes remaining) := by
                      rw [suffixShapes]
              _ = modulePathShapes (first :: extraParts) ++
                    sourceTokenShapes remaining := by
                      simp [modulePathShapes, List.append_assoc]

private def parseImportsFuel (fuel : Nat) (reversedImports : List ParsedImport)
    (tokens : List SourceToken) :
    Except SourceParserError (List ParsedImport × List SourceToken) := do
  match fuel with
  | 0 => throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
  | Nat.succ remainingFuel =>
      match matchKeyword tokens "import" with
      | none => pure (reversedImports.reverse, tokens)
      | some (start, afterImport) =>
          let (moduleName, _, afterPath) ←
            parseModulePath (afterImport.length + 1) afterImport
          let (finish, afterSemicolon) ← expectSymbol afterPath ";"
          let imported := ParsedImport.mk moduleName
            (coverSpan start.span finish.span)
          parseImportsFuel remainingFuel (imported :: reversedImports) afterSemicolon


/-- Token shape of one syntactically valid import entry. -/
private def importEntryShapes (parts : List String) :
    List (SourceTokenKind × String) :=
  [(SourceTokenKind.identifier, "import")] ++
    modulePathShapes parts ++ [(SourceTokenKind.symbol, ";")]

/-- Concatenated token shape of an ordered list of import entries. -/
private def importEntriesShapes : List (List String) → List (SourceTokenKind × String)
  | [] => []
  | parts :: rest => importEntryShapes parts ++ importEntriesShapes rest

/--
Every successful import-list parse consumes only import-path-semicolon entries,
preserves their source order, and leaves the exact unconsumed token suffix.
The resulting module-name projection agrees with the parsed paths.
-/
theorem parseImportsFuel_success_shapes :
    ∀ (fuel : Nat) (reversedImports : List ParsedImport)
      (tokens : List SourceToken) (imports : List ParsedImport)
      (remaining : List SourceToken),
      parseImportsFuel fuel reversedImports tokens = .ok (imports, remaining) →
      ∃ modulePaths : List (List String),
        imports.map ParsedImport.moduleName =
          reversedImports.reverse.map ParsedImport.moduleName ++
            modulePaths.map (fun parts => String.intercalate "." parts) ∧
        sourceTokenShapes tokens =
          importEntriesShapes modulePaths ++ sourceTokenShapes remaining := by
  intro fuel
  induction fuel with
  | zero =>
      intro reversedImports tokens imports remaining accepted
      simp [parseImportsFuel, sourceParserThrow_eq] at accepted
  | succ fuel ih =>
      intro reversedImports tokens imports remaining accepted
      cases keywordResult : matchKeyword tokens "import" with
      | none =>
          have parsed :
              parseImportsFuel (Nat.succ fuel) reversedImports tokens =
                .ok (reversedImports.reverse, tokens) := by
            simp [parseImportsFuel, keywordResult, Pure.pure, Except.pure]
          rw [parsed] at accepted
          have resultEquality :
              (reversedImports.reverse, tokens) = (imports, remaining) := by
            injection accepted
          cases resultEquality
          refine ⟨[], ?_, ?_⟩
          · simp [importEntriesShapes]
          · simp [importEntriesShapes, sourceTokenShapes]
      | some keywordPair =>
          obtain ⟨start, afterImport⟩ := keywordPair
          cases pathResult :
              parseModulePath (afterImport.length + 1) afterImport with
          | error error =>
              simp [parseImportsFuel, keywordResult, pathResult,
                Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
          | ok pathTriple =>
              obtain ⟨moduleName, moduleSpan, afterPath⟩ := pathTriple
              cases semicolonResult : expectSymbol afterPath ";" with
              | error error =>
                  simp [parseImportsFuel, keywordResult, pathResult, semicolonResult,
                    Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
              | ok semicolonTriple =>
                  obtain ⟨finish, afterSemicolon⟩ := semicolonTriple
                  let imported := ParsedImport.mk moduleName
                    (coverSpan start.span finish.span)
                  cases recursiveResult :
                      parseImportsFuel fuel (imported :: reversedImports) afterSemicolon with
                  | error error =>
                      simp [parseImportsFuel, keywordResult, pathResult, semicolonResult,
                        recursiveResult, imported, Bind.bind, Except.bind,
                        Pure.pure, Except.pure] at accepted
                  | ok recursivePair =>
                      obtain ⟨parsedImports, parsedRemaining⟩ := recursivePair
                      have parsed :
                          parseImportsFuel (Nat.succ fuel) reversedImports tokens =
                            .ok (parsedImports, parsedRemaining) := by
                        simp [parseImportsFuel, keywordResult, pathResult, semicolonResult,
                          recursiveResult, imported, Bind.bind, Except.bind,
                          Pure.pure, Except.pure]
                      rw [parsed] at accepted
                      have resultEquality :
                          (parsedImports, parsedRemaining) = (imports, remaining) := by
                        injection accepted
                      cases resultEquality
                      obtain ⟨parts, _, moduleNameEq, pathShapes⟩ :=
                        parseModulePath_success_shapes
                          (fuel := afterImport.length + 1) (tokens := afterImport)
                          (moduleName := moduleName) (span := moduleSpan)
                          (remaining := afterPath) pathResult
                      have keywordShapes := matchKeyword_success_shapes keywordResult
                      have semicolonShapes := expectSymbol_success_shapes semicolonResult
                      obtain ⟨restPaths, restNames, restShapes⟩ :=
                        ih (reversedImports := imported :: reversedImports)
                          (tokens := afterSemicolon) (imports := imports)
                          (remaining := remaining) recursiveResult
                      refine ⟨parts :: restPaths, ?_, ?_⟩
                      · rw [restNames]
                        have reverseCons :
                            (imported :: reversedImports).reverse =
                              reversedImports.reverse ++ [imported] := by
                          simp
                        rw [reverseCons, List.map_append]
                        simp [imported, moduleNameEq, List.append_assoc]
                      · calc
                          sourceTokenShapes tokens =
                              (SourceTokenKind.identifier, "import") ::
                                sourceTokenShapes afterImport := keywordShapes
                          _ = [(SourceTokenKind.identifier, "import")] ++
                                (modulePathShapes parts ++ sourceTokenShapes afterPath) := by
                                  rw [pathShapes]
                                  rfl
                          _ = ([(SourceTokenKind.identifier, "import")] ++
                                modulePathShapes parts) ++
                                sourceTokenShapes afterPath := by
                                  simp [List.append_assoc]
                          _ = ([(SourceTokenKind.identifier, "import")] ++
                                modulePathShapes parts) ++
                                ([(SourceTokenKind.symbol, ";")] ++
                                  sourceTokenShapes afterSemicolon) := by
                                  rw [semicolonShapes]
                                  simp [List.append_assoc]
                          _ = importEntryShapes parts ++
                                sourceTokenShapes afterSemicolon := by
                                  simp [importEntryShapes, List.append_assoc]
                          _ = importEntryShapes parts ++
                                (importEntriesShapes restPaths ++
                                  sourceTokenShapes remaining) := by
                                  rw [restShapes]
                          _ = importEntriesShapes (parts :: restPaths) ++
                                sourceTokenShapes remaining := by
                                  simp [importEntriesShapes, List.append_assoc]


/--
Every successful bounded import-list parse leaves an exact suffix of its input.
Each import keyword, dotted path, and terminating semicolon is consumed before
the recursive parser processes the next import.
-/
theorem parseImportsFuel_success_suffix :
    ∀ (fuel : Nat) (reversedImports : List ParsedImport)
      (tokens : List SourceToken) (imports : List ParsedImport)
      (remaining : List SourceToken),
      parseImportsFuel fuel reversedImports tokens = .ok (imports, remaining) →
      sourceTokenSuffix remaining tokens := by
  intro fuel
  induction fuel with
  | zero =>
      intro reversedImports tokens imports remaining accepted
      simp [parseImportsFuel, sourceParserThrow_eq] at accepted
  | succ fuel ih =>
      intro reversedImports tokens imports remaining accepted
      cases keywordResult : matchKeyword tokens "import" with
      | none =>
          have parsed :
              parseImportsFuel (Nat.succ fuel) reversedImports tokens =
                .ok (reversedImports.reverse, tokens) := by
            simp [parseImportsFuel, keywordResult, Pure.pure, Except.pure]
          rw [parsed] at accepted
          have resultEquality :
              (reversedImports.reverse, tokens) = (imports, remaining) := by
            injection accepted
          have remainingEquality : remaining = tokens :=
            (congrArg Prod.snd resultEquality).symm
          subst remaining
          exact ⟨[], by simp⟩
      | some keywordPair =>
          obtain ⟨start, afterImport⟩ := keywordPair
          cases pathResult :
              parseModulePath (afterImport.length + 1) afterImport with
          | error pathError =>
              simp [parseImportsFuel, keywordResult, pathResult,
                Bind.bind, Except.bind] at accepted
          | ok pathTriple =>
              obtain ⟨moduleName, moduleSpan, afterPath⟩ := pathTriple
              cases semicolonResult : expectSymbol afterPath ";" with
              | error semicolonError =>
                  simp [parseImportsFuel, keywordResult, pathResult, semicolonResult,
                    Bind.bind, Except.bind] at accepted
              | ok semicolonTriple =>
                  obtain ⟨finish, afterSemicolon⟩ := semicolonTriple
                  let imported := ParsedImport.mk moduleName
                    (coverSpan start.span finish.span)
                  cases recursiveResult :
                      parseImportsFuel fuel (imported :: reversedImports) afterSemicolon with
                  | error recursiveError =>
                      simp [parseImportsFuel, keywordResult, pathResult, semicolonResult,
                        recursiveResult, imported, Bind.bind, Except.bind] at accepted
                  | ok recursivePair =>
                      obtain ⟨parsedImports, parsedRemaining⟩ := recursivePair
                      have parsed :
                          parseImportsFuel (Nat.succ fuel) reversedImports tokens =
                            .ok (parsedImports, parsedRemaining) := by
                        simp [parseImportsFuel, keywordResult, pathResult, semicolonResult,
                          recursiveResult, imported, Bind.bind, Except.bind,
                          Pure.pure, Except.pure]
                      rw [parsed] at accepted
                      have resultEquality :
                          (parsedImports, parsedRemaining) = (imports, remaining) := by
                        injection accepted
                      have remainingEquality : remaining = parsedRemaining :=
                        (congrArg Prod.snd resultEquality).symm
                      subst remaining
                      have keywordSuffix := matchKeyword_success_suffix keywordResult
                      have pathSuffix := parseModulePath_success_suffix
                        (afterImport.length + 1) afterImport moduleName moduleSpan
                        afterPath pathResult
                      have semicolonSuffix := expectSymbol_success_suffix semicolonResult
                      have recursiveSuffix := ih
                        (imported :: reversedImports) afterSemicolon
                        parsedImports parsedRemaining recursiveResult
                      exact sourceTokenSuffix_trans keywordSuffix
                        (sourceTokenSuffix_trans pathSuffix
                          (sourceTokenSuffix_trans semicolonSuffix recursiveSuffix))



private def declarationName : ParsedDeclaration → String
  | .value name _ _ _ => name
  | .function name _ _ _ _ _ => name

private def declarationSpan : ParsedDeclaration → SourceLexSpan
  | .value _ _ _ span => span
  | .function _ _ _ _ _ span => span

/-- Parse one value or function declaration, including its terminating semicolon. -/
def parseDeclaration (tokens : List SourceToken) :
    Except SourceParserError (ParsedDeclaration × List SourceToken) := do
  match matchKeyword tokens "let" with
  | some (start, afterLet) =>
      let (name, _, afterName) ← parseIdentifier afterLet
      let (_, afterColon) ← expectSymbol afterName ":"
      let (declaredType, afterType) ← parseSourceType 129 1 afterColon
      let (_, afterEquals) ← expectSymbol afterType "="
      let (value, afterValue) ←
        parseExpression (tokens.length * 4 + 1) 1 0 afterEquals
      validateParsedExprDepth value (tokens.length + 1)
      let (finish, remaining) ← expectSymbol afterValue ";"
      pure (.value name declaredType value (coverSpan start.span finish.span), remaining)
  | none =>
      match matchKeyword tokens "fn" with
      | none => throw (parserError "E_EXPECTED_KEYWORD" (currentSpan tokens))
      | some (start, afterFn) =>
          let (name, _, afterName) ← parseIdentifier afterFn
          let (_, afterOpen) ← expectSymbol afterName "("
          let (parameter, _, afterParameter) ← parseIdentifier afterOpen
          let (_, afterColon) ← expectSymbol afterParameter ":"
          let (parameterType, afterParameterType) ←
            parseSourceType 129 1 afterColon
          let (_, afterClose) ← expectSymbol afterParameterType ")"
          let (_, afterArrow) ← expectSymbol afterClose "->"
          let (resultType, afterResultType) ←
            parseSourceType 129 1 afterArrow
          let (_, afterEquals) ← expectSymbol afterResultType "="
          let (body, afterBody) ←
            parseExpression (tokens.length * 4 + 1) 1 0 afterEquals
          validateParsedExprDepth body (tokens.length + 1)
          let (finish, remaining) ← expectSymbol afterBody ";"
          pure (
            .function name parameter parameterType resultType body
              (coverSpan start.span finish.span),
            remaining
          )

/--
Every successful value or function declaration consumes an exact prefix of
the input token stream, including its terminating semicolon.
-/
theorem parseDeclaration_success_suffix
    {tokens remaining : List SourceToken} {declaration : ParsedDeclaration}
    (accepted : parseDeclaration tokens = .ok (declaration, remaining)) :
    sourceTokenSuffix remaining tokens := by
  cases letResult : matchKeyword tokens "let" with
  | some letPair =>
      obtain ⟨start, afterLet⟩ := letPair
      cases nameResult : parseIdentifier afterLet with
      | error nameError =>
          simp [parseDeclaration, letResult, nameResult,
            Bind.bind, Except.bind] at accepted
      | ok nameTriple =>
          obtain ⟨name, nameSpan, afterName⟩ := nameTriple
          cases colonResult : expectSymbol afterName ":" with
          | error colonError =>
              simp [parseDeclaration, letResult, nameResult, colonResult,
                Bind.bind, Except.bind] at accepted
          | ok colonPair =>
              obtain ⟨colon, afterColon⟩ := colonPair
              cases typeResult : parseSourceType 129 1 afterColon with
              | error typeError =>
                  simp [parseDeclaration, letResult, nameResult, colonResult,
                    typeResult, Bind.bind, Except.bind] at accepted
              | ok typePair =>
                  obtain ⟨declaredType, afterType⟩ := typePair
                  cases equalsResult : expectSymbol afterType "=" with
                  | error equalsError =>
                      simp [parseDeclaration, letResult, nameResult, colonResult,
                        typeResult, equalsResult, Bind.bind, Except.bind] at accepted
                  | ok equalsPair =>
                      obtain ⟨equals, afterEquals⟩ := equalsPair
                      cases valueResult :
                          parseExpression (tokens.length * 4 + 1) 1 0 afterEquals with
                      | error valueError =>
                          simp [parseDeclaration, letResult, nameResult, colonResult,
                            typeResult, equalsResult, valueResult,
                            Bind.bind, Except.bind] at accepted
                      | ok valuePair =>
                          obtain ⟨value, afterValue⟩ := valuePair
                          cases depthResult :
                              validateParsedExprDepth value (tokens.length + 1) with
                          | error depthError =>
                              simp [parseDeclaration, letResult, nameResult, colonResult,
                                typeResult, equalsResult, valueResult, depthResult,
                                Bind.bind, Except.bind] at accepted
                          | ok _ =>
                              cases semicolonResult : expectSymbol afterValue ";" with
                              | error semicolonError =>
                                  simp [parseDeclaration, letResult, nameResult, colonResult,
                                    typeResult, equalsResult, valueResult, depthResult,
                                    semicolonResult, Bind.bind, Except.bind] at accepted
                              | ok semicolonPair =>
                                  obtain ⟨finish, afterSemicolon⟩ := semicolonPair
                                  let parsedDeclaration :=
                                    ParsedDeclaration.value name declaredType value
                                      (coverSpan start.span finish.span)
                                  have parsed :
                                      parseDeclaration tokens =
                                        .ok (parsedDeclaration, afterSemicolon) := by
                                    simp [parseDeclaration, letResult, nameResult, colonResult,
                                      typeResult, equalsResult, valueResult, depthResult,
                                      semicolonResult, parsedDeclaration,
                                      Bind.bind, Except.bind, Pure.pure, Except.pure]
                                  rw [parsed] at accepted
                                  have resultEquality :
                                      (parsedDeclaration, afterSemicolon) =
                                        (declaration, remaining) := by
                                    injection accepted
                                  have remainingEquality : remaining = afterSemicolon :=
                                    (congrArg Prod.snd resultEquality).symm
                                  subst remaining
                                  have s1 := matchKeyword_success_suffix letResult
                                  have s2 := parseIdentifier_success_suffix nameResult
                                  have s3 := expectSymbol_success_suffix colonResult
                                  have s4 := parseSourceType_success_suffix 129 1
                                    afterColon declaredType afterType typeResult
                                  have s5 := expectSymbol_success_suffix equalsResult
                                  have s6 := parseExpression_success_suffix valueResult
                                  have s7 := expectSymbol_success_suffix semicolonResult
                                  exact sourceTokenSuffix_trans s1
                                    (sourceTokenSuffix_trans s2
                                      (sourceTokenSuffix_trans s3
                                        (sourceTokenSuffix_trans s4
                                          (sourceTokenSuffix_trans s5
                                            (sourceTokenSuffix_trans s6 s7)))))
  | none =>
      cases functionResult : matchKeyword tokens "fn" with
      | none =>
          simp [parseDeclaration, letResult, functionResult,
            sourceParserThrow_eq, Bind.bind, Except.bind] at accepted
      | some functionPair =>
          obtain ⟨start, afterFn⟩ := functionPair
          cases nameResult : parseIdentifier afterFn with
          | error nameError =>
              simp [parseDeclaration, letResult, functionResult, nameResult,
                Bind.bind, Except.bind] at accepted
          | ok nameTriple =>
              obtain ⟨name, nameSpan, afterName⟩ := nameTriple
              cases openResult : expectSymbol afterName "(" with
              | error openError =>
                  simp [parseDeclaration, letResult, functionResult,
                    nameResult, openResult, Bind.bind, Except.bind] at accepted
              | ok openPair =>
                  obtain ⟨openToken, afterOpen⟩ := openPair
                  cases parameterResult : parseIdentifier afterOpen with
                  | error parameterError =>
                      simp [parseDeclaration, letResult, functionResult, nameResult,
                        openResult, parameterResult, Bind.bind, Except.bind] at accepted
                  | ok parameterTriple =>
                      obtain ⟨parameter, parameterSpan, afterParameter⟩ := parameterTriple
                      cases colonResult : expectSymbol afterParameter ":" with
                      | error colonError =>
                          simp [parseDeclaration, letResult, functionResult, nameResult,
                            openResult, parameterResult, colonResult,
                            Bind.bind, Except.bind] at accepted
                      | ok colonPair =>
                          obtain ⟨colon, afterColon⟩ := colonPair
                          cases parameterTypeResult :
                              parseSourceType 129 1 afterColon with
                          | error typeError =>
                              simp [parseDeclaration, letResult, functionResult, nameResult,
                                openResult, parameterResult, colonResult, parameterTypeResult,
                                Bind.bind, Except.bind] at accepted
                          | ok parameterTypePair =>
                              obtain ⟨parameterType, afterParameterType⟩ := parameterTypePair
                              cases closeResult : expectSymbol afterParameterType ")" with
                              | error closeError =>
                                  simp [parseDeclaration, letResult, functionResult, nameResult,
                                    openResult, parameterResult, colonResult, parameterTypeResult,
                                    closeResult, Bind.bind, Except.bind] at accepted
                              | ok closePair =>
                                  obtain ⟨closeToken, afterClose⟩ := closePair
                                  cases arrowResult : expectSymbol afterClose "->" with
                                  | error arrowError =>
                                      simp [parseDeclaration, letResult, functionResult, nameResult,
                                        openResult, parameterResult, colonResult, parameterTypeResult,
                                        closeResult, arrowResult, Bind.bind, Except.bind] at accepted
                                  | ok arrowPair =>
                                      obtain ⟨arrow, afterArrow⟩ := arrowPair
                                      cases resultTypeResult :
                                          parseSourceType 129 1 afterArrow with
                                      | error resultTypeError =>
                                          simp [parseDeclaration, letResult, functionResult,
                                            nameResult, openResult, parameterResult, colonResult,
                                            parameterTypeResult, closeResult, arrowResult,
                                            resultTypeResult, Bind.bind, Except.bind] at accepted
                                      | ok resultTypePair =>
                                          obtain ⟨resultType, afterResultType⟩ := resultTypePair
                                          cases equalsResult : expectSymbol afterResultType "=" with
                                          | error equalsError =>
                                              simp [parseDeclaration, letResult, functionResult,
                                                nameResult, openResult, parameterResult, colonResult,
                                                parameterTypeResult, closeResult, arrowResult,
                                                resultTypeResult, equalsResult,
                                                Bind.bind, Except.bind] at accepted
                                          | ok equalsPair =>
                                              obtain ⟨equals, afterEquals⟩ := equalsPair
                                              cases bodyResult :
                                                  parseExpression (tokens.length * 4 + 1) 1 0 afterEquals with
                                              | error bodyError =>
                                                  simp [parseDeclaration, letResult, functionResult,
                                                    nameResult, openResult, parameterResult, colonResult,
                                                    parameterTypeResult, closeResult, arrowResult,
                                                    resultTypeResult, equalsResult, bodyResult,
                                                    Bind.bind, Except.bind] at accepted
                                              | ok bodyPair =>
                                                  obtain ⟨body, afterBody⟩ := bodyPair
                                                  cases depthResult :
                                                      validateParsedExprDepth body (tokens.length + 1) with
                                                  | error depthError =>
                                                      simp [parseDeclaration, letResult, functionResult,
                                                        nameResult, openResult, parameterResult, colonResult,
                                                        parameterTypeResult, closeResult, arrowResult,
                                                        resultTypeResult, equalsResult, bodyResult, depthResult,
                                                        Bind.bind, Except.bind] at accepted
                                                  | ok _ =>
                                                      cases semicolonResult : expectSymbol afterBody ";" with
                                                      | error semicolonError =>
                                                          simp [parseDeclaration, letResult, functionResult,
                                                            nameResult, openResult, parameterResult, colonResult,
                                                            parameterTypeResult, closeResult, arrowResult,
                                                            resultTypeResult, equalsResult, bodyResult,
                                                            depthResult, semicolonResult,
                                                            Bind.bind, Except.bind] at accepted
                                                      | ok semicolonPair =>
                                                          obtain ⟨finish, afterSemicolon⟩ := semicolonPair
                                                          let parsedDeclaration :=
                                                            ParsedDeclaration.function name parameter
                                                              parameterType resultType body
                                                              (coverSpan start.span finish.span)
                                                          have parsed :
                                                              parseDeclaration tokens =
                                                                .ok (parsedDeclaration, afterSemicolon) := by
                                                            simp [parseDeclaration, letResult, functionResult,
                                                              nameResult, openResult, parameterResult,
                                                              colonResult, parameterTypeResult, closeResult,
                                                              arrowResult, resultTypeResult, equalsResult,
                                                              bodyResult, depthResult, semicolonResult,
                                                              parsedDeclaration, Bind.bind, Except.bind,
                                                              Pure.pure, Except.pure]
                                                          rw [parsed] at accepted
                                                          have resultEquality :
                                                              (parsedDeclaration, afterSemicolon) =
                                                                (declaration, remaining) := by
                                                            injection accepted
                                                          have remainingEquality : remaining = afterSemicolon :=
                                                            (congrArg Prod.snd resultEquality).symm
                                                          subst remaining
                                                          have s1 := matchKeyword_success_suffix functionResult
                                                          have s2 := parseIdentifier_success_suffix nameResult
                                                          have s3 := expectSymbol_success_suffix openResult
                                                          have s4 := parseIdentifier_success_suffix parameterResult
                                                          have s5 := expectSymbol_success_suffix colonResult
                                                          have s6 := parseSourceType_success_suffix 129 1
                                                            afterColon parameterType afterParameterType
                                                            parameterTypeResult
                                                          have s7 := expectSymbol_success_suffix closeResult
                                                          have s8 := expectSymbol_success_suffix arrowResult
                                                          have s9 := parseSourceType_success_suffix 129 1
                                                            afterArrow resultType afterResultType resultTypeResult
                                                          have s10 := expectSymbol_success_suffix equalsResult
                                                          have s11 := parseExpression_success_suffix bodyResult
                                                          have s12 := expectSymbol_success_suffix semicolonResult
                                                          exact sourceTokenSuffix_trans s1
                                                            (sourceTokenSuffix_trans s2
                                                              (sourceTokenSuffix_trans s3
                                                                (sourceTokenSuffix_trans s4
                                                                  (sourceTokenSuffix_trans s5
                                                                    (sourceTokenSuffix_trans s6
                                                                      (sourceTokenSuffix_trans s7
                                                                        (sourceTokenSuffix_trans s8
                                                                          (sourceTokenSuffix_trans s9
                                                                            (sourceTokenSuffix_trans s10
                                                                              (sourceTokenSuffix_trans s11 s12))))))))))

private def parseDeclarationsFuel (fuel : Nat)
    (reversedDeclarations : List ParsedDeclaration)
    (seenNames : List (String × SourceLexSpan))
    (tokens : List SourceToken) :
    Except SourceParserError (List ParsedDeclaration × List SourceToken) := do
  match fuel with
  | 0 => throw (parserError "E_PARSE_DEPTH" (currentSpan tokens))
  | Nat.succ remainingFuel =>
      let startsDeclaration :=
        match tokens with
        | token :: _ =>
            token.kind == .identifier &&
              (token.value == "let" || token.value == "fn")
        | [] => false
      if !startsDeclaration then
        pure (reversedDeclarations.reverse, tokens)
      else
        let (declaration, remaining) ← parseDeclaration tokens
        let name := declarationName declaration
        match seenNames.find? (fun entry => entry.1 == name) with
        | some (_, previous) =>
            throw {
              code := "E_DUPLICATE_DECLARATION"
              span := declarationSpan declaration
              previousSpan := some previous
            }
        | none =>
            let nextSeen := (name, declarationSpan declaration) :: seenNames
            parseDeclarationsFuel remainingFuel
              (declaration :: reversedDeclarations) nextSeen remaining

/--
Every successful bounded declaration-list parse leaves an exact suffix of its
input. Declarations are consumed in order, and the recursive list parser
preserves the remaining suffix.
-/
theorem parseDeclarationsFuel_success_suffix :
    ∀ (fuel : Nat) (reversedDeclarations : List ParsedDeclaration)
      (seenNames : List (String × SourceLexSpan))
      (tokens : List SourceToken) (declarations : List ParsedDeclaration)
      (remaining : List SourceToken),
      parseDeclarationsFuel fuel reversedDeclarations seenNames tokens =
        .ok (declarations, remaining) →
      sourceTokenSuffix remaining tokens := by
  intro fuel
  induction fuel with
  | zero =>
      intro reversedDeclarations seenNames tokens declarations remaining accepted
      simp [parseDeclarationsFuel, sourceParserThrow_eq] at accepted
  | succ fuel ih =>
      intro reversedDeclarations seenNames tokens declarations remaining accepted
      let startsDeclaration :=
        match tokens with
        | token :: _ =>
            token.kind == SourceTokenKind.identifier &&
              (token.value == "let" || token.value == "fn")
        | [] => false
      cases starts : startsDeclaration with
      | false =>
          have stopped :
              parseDeclarationsFuel (Nat.succ fuel) reversedDeclarations
                seenNames tokens = .ok (reversedDeclarations.reverse, tokens) := by
            simp [parseDeclarationsFuel, startsDeclaration, starts,
              Pure.pure, Except.pure]
          rw [stopped] at accepted
          have resultEquality :
              (reversedDeclarations.reverse, tokens) = (declarations, remaining) := by
            injection accepted
          have remainingEquality : remaining = tokens :=
            (congrArg Prod.snd resultEquality).symm
          subst remaining
          exact ⟨[], by simp⟩
      | true =>
          cases declarationResult : parseDeclaration tokens with
          | error declarationError =>
              simp [parseDeclarationsFuel, startsDeclaration, starts,
                declarationResult, Bind.bind, Except.bind] at accepted
          | ok declarationPair =>
              obtain ⟨declaration, afterDeclaration⟩ := declarationPair
              let name := declarationName declaration
              let nextSeen := (name, declarationSpan declaration) :: seenNames
              cases duplicateResult :
                  seenNames.find? (fun entry => entry.1 == name) with
              | some duplicate =>
                  simp [parseDeclarationsFuel, startsDeclaration, starts,
                    declarationResult, name, duplicateResult,
                    Bind.bind, Except.bind] at accepted
              | none =>
                  cases recursiveResult :
                      parseDeclarationsFuel fuel
                        (declaration :: reversedDeclarations) nextSeen afterDeclaration with
                  | error recursiveError =>
                      simp [parseDeclarationsFuel, startsDeclaration, starts,
                        declarationResult, name, nextSeen, duplicateResult,
                        recursiveResult, Bind.bind, Except.bind] at accepted
                  | ok recursivePair =>
                      obtain ⟨finalDeclarations, finalRemaining⟩ := recursivePair
                      have parsed :
                          parseDeclarationsFuel (Nat.succ fuel) reversedDeclarations
                            seenNames tokens = .ok (finalDeclarations, finalRemaining) := by
                        simp [parseDeclarationsFuel, startsDeclaration, starts,
                          declarationResult, name, nextSeen, duplicateResult,
                          recursiveResult, Bind.bind, Except.bind,
                          Pure.pure, Except.pure]
                      rw [parsed] at accepted
                      have resultEquality :
                          (finalDeclarations, finalRemaining) =
                            (declarations, remaining) := by
                        injection accepted
                      have remainingEquality : remaining = finalRemaining :=
                        (congrArg Prod.snd resultEquality).symm
                      subst remaining
                      have declarationSuffix := parseDeclaration_success_suffix declarationResult
                      have recursiveSuffix :=
                        ih (declaration :: reversedDeclarations) nextSeen
                          afterDeclaration finalDeclarations finalRemaining recursiveResult
                      exact sourceTokenSuffix_trans declarationSuffix recursiveSuffix


/-- Parse a complete v0.1 module, preserving source names and source spans. -/
def parseModuleSource (source : String) (sourceName : String := "<source>") :
    Except SourceParserError ParsedModule := do
  let tokens ←
    match lexSource source sourceName with
    | .ok tokens => pure tokens
    | .error error => throw (lexErrorToParserError sourceName error)
  let (start, afterModule) ← expectKeyword tokens "module"
  let (moduleName, _, afterModulePath) ←
    parseModulePath (tokens.length + 1) afterModule
  let (_, afterHeader) ← expectSymbol afterModulePath ";"
  let (imports, afterImports) ←
    parseImportsFuel (tokens.length + 1) [] afterHeader
  let (declarations, afterDeclarations) ←
    parseDeclarationsFuel (tokens.length + 1) [] [] afterImports
  let (runExpression, afterRun) ←
    match matchKeyword afterDeclarations "run" with
    | none => pure (none, afterDeclarations)
    | some (_, afterRunKeyword) => do
        let (expression, remaining) ←
          parseExpression (tokens.length * 4 + 1) 1 0 afterRunKeyword
        validateParsedExprDepth expression (tokens.length + 1)
        let (_, afterSemicolon) ← expectSymbol remaining ";"
        pure (some expression, afterSemicolon)
  match afterRun with
  | [eof] =>
      if eof.kind == .eof then
        pure {
          name := moduleName
          imports := imports
          declarations := declarations
          runExpression := runExpression
          span := coverSpan start.span eof.span
        }
      else throw (parserError "E_UNEXPECTED_TOKEN" eof.span)
  | token :: _ => throw (parserError "E_UNEXPECTED_TOKEN" token.span)
  | [] => throw (parserError "E_INTERNAL_MISSING_EOF" (emptySpan sourceName))

/--
A successfully parsed module leaves exactly one EOF token, and that token is
the final suffix of the lexer output. Thus all preceding source tokens have
been consumed by the header, imports, declarations, and optional run clause.
-/
theorem parseModuleSource_success_eof_suffix
    {source sourceName : String} {module : ParsedModule}
    (accepted : parseModuleSource source sourceName = .ok module) :
    ∃ tokens eof,
      lexSource source sourceName = .ok tokens ∧
      eof.kind = .eof ∧ sourceTokenSuffix [eof] tokens := by
  cases lexResult : lexSource source sourceName with
  | error lexError =>
      simp [parseModuleSource, sourceParserThrow_eq, lexResult, Bind.bind, Except.bind] at accepted
  | ok tokens =>
      cases moduleResult : expectKeyword tokens "module" with
      | error moduleError =>
          simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult,
            Bind.bind, Except.bind] at accepted
      | ok modulePair =>
          obtain ⟨start, afterModule⟩ := modulePair
          cases pathResult :
              parseModulePath (tokens.length + 1) afterModule with
          | error pathError =>
              simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult, pathResult,
                Bind.bind, Except.bind] at accepted
          | ok pathTriple =>
              obtain ⟨moduleName, _, afterModulePath⟩ := pathTriple
              cases headerResult : expectSymbol afterModulePath ";" with
              | error headerError =>
                  simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult, pathResult,
                    headerResult, Bind.bind, Except.bind] at accepted
              | ok headerPair =>
                  obtain ⟨headerSemicolon, afterHeader⟩ := headerPair
                  cases importsResult :
                      parseImportsFuel (tokens.length + 1) [] afterHeader with
                  | error importsError =>
                      simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult, pathResult,
                        headerResult, importsResult, Bind.bind, Except.bind] at accepted
                  | ok importsPair =>
                      obtain ⟨imports, afterImports⟩ := importsPair
                      cases declarationsResult :
                          parseDeclarationsFuel (tokens.length + 1) [] [] afterImports with
                      | error declarationsError =>
                          simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult, pathResult,
                            headerResult, importsResult, declarationsResult,
                            Bind.bind, Except.bind] at accepted
                      | ok declarationsPair =>
                          obtain ⟨declarations, afterDeclarations⟩ := declarationsPair
                          cases runResult : matchKeyword afterDeclarations "run" with
                          | none =>
                              cases afterDeclarations with
                              | nil =>
                                  simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult, pathResult,
                                    headerResult, importsResult, declarationsResult, runResult,
                                    Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
                              | cons eof tail =>
                                  cases tail with
                                  | nil =>
                                      cases eofCheck : (eof.kind == .eof) with
                                      | false =>
                                          simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult,
                                            pathResult, headerResult, importsResult,
                                            declarationsResult, runResult, eofCheck,
                                            Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
                                      | true =>
                                          have eofKind : eof.kind = .eof := by
                                            simpa [sourceTokenKind_beq_eq] using eofCheck
                                          have h1 := expectKeyword_success_suffix moduleResult
                                          have h2 := parseModulePath_success_suffix
                                            (tokens.length + 1) afterModule
                                            moduleName _ afterModulePath pathResult
                                          have h3 := expectSymbol_success_suffix headerResult
                                          have h4 := parseImportsFuel_success_suffix
                                            (tokens.length + 1) [] afterHeader
                                            imports afterImports importsResult
                                          have h5 := parseDeclarationsFuel_success_suffix
                                            (tokens.length + 1) [] [] afterImports
                                            declarations afterDeclarations declarationsResult
                                          have prefixSuffix := sourceTokenSuffix_trans h1
                                            (sourceTokenSuffix_trans h2
                                              (sourceTokenSuffix_trans h3
                                                (sourceTokenSuffix_trans h4 h5)))
                                          have eofSuffix : sourceTokenSuffix [eof] afterDeclarations := by
                                            exact ⟨[], by simp⟩
                                          exact ⟨tokens, eof, lexResult, eofKind,
                                            sourceTokenSuffix_trans prefixSuffix eofSuffix⟩
                                  | cons extra rest =>
                                      simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult,
                                        pathResult, headerResult, importsResult,
                                        declarationsResult, runResult, Bind.bind,
                                        Except.bind, Pure.pure, Except.pure] at accepted
                          | some runPair =>
                              obtain ⟨runToken, afterRunKeyword⟩ := runPair
                              cases expressionResult :
                                  parseExpression (tokens.length * 4 + 1) 1 0 afterRunKeyword with
                              | error expressionError =>
                                  simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult,
                                    pathResult, headerResult, importsResult,
                                    declarationsResult, runResult, expressionResult,
                                    Bind.bind, Except.bind] at accepted
                              | ok expressionPair =>
                                  obtain ⟨expression, afterExpression⟩ := expressionPair
                                  cases depthResult :
                                      validateParsedExprDepth expression (tokens.length + 1) with
                                  | error depthError =>
                                      simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult,
                                        pathResult, headerResult, importsResult,
                                        declarationsResult, runResult, expressionResult,
                                        depthResult, Bind.bind, Except.bind] at accepted
                                  | ok _ =>
                                      cases semicolonResult :
                                          expectSymbol afterExpression ";" with
                                      | error semicolonError =>
                                          simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult,
                                            pathResult, headerResult, importsResult,
                                            declarationsResult, runResult, expressionResult,
                                            depthResult, semicolonResult,
                                            Bind.bind, Except.bind] at accepted
                                      | ok semicolonPair =>
                                          obtain ⟨runSemicolon, afterRun⟩ := semicolonPair
                                          cases afterRun with
                                          | nil =>
                                              simp [parseModuleSource, sourceParserThrow_eq, lexResult, moduleResult,
                                                pathResult, headerResult, importsResult,
                                                declarationsResult, runResult, expressionResult,
                                                depthResult, semicolonResult,
                                                Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted
                                          | cons eof tail =>
                                              cases tail with
                                              | nil =>
                                                  cases eofCheck : (eof.kind == .eof) with
                                                  | false =>
                                                      simp [parseModuleSource, sourceParserThrow_eq, lexResult,
                                                        moduleResult, pathResult, headerResult,
                                                        importsResult, declarationsResult,
                                                        runResult, expressionResult, depthResult,
                                                        semicolonResult, eofCheck, Bind.bind,
                                                        Except.bind, Pure.pure, Except.pure] at accepted
                                                  | true =>
                                                      have eofKind : eof.kind = .eof := by
                                                        simpa [sourceTokenKind_beq_eq] using eofCheck
                                                      have h1 := expectKeyword_success_suffix moduleResult
                                                      have h2 := parseModulePath_success_suffix
                                                        (tokens.length + 1) afterModule
                                                        moduleName _ afterModulePath pathResult
                                                      have h3 := expectSymbol_success_suffix headerResult
                                                      have h4 := parseImportsFuel_success_suffix
                                                        (tokens.length + 1) [] afterHeader
                                                        imports afterImports importsResult
                                                      have h5 := parseDeclarationsFuel_success_suffix
                                                        (tokens.length + 1) [] [] afterImports
                                                        declarations afterDeclarations declarationsResult
                                                      have h6 := matchKeyword_success_suffix runResult
                                                      have h7 := parseExpression_success_suffix expressionResult
                                                      have h8 := expectSymbol_success_suffix semicolonResult
                                                      have prefix12 := sourceTokenSuffix_trans h1 h2
                                                      have prefix123 := sourceTokenSuffix_trans prefix12 h3
                                                      have prefix1234 := sourceTokenSuffix_trans prefix123 h4
                                                      have prefix12345 := sourceTokenSuffix_trans prefix1234 h5
                                                      have prefix123456 := sourceTokenSuffix_trans prefix12345 h6
                                                      have prefixSuffix := sourceTokenSuffix_trans prefix123456 h7
                                                      have prefixAll := sourceTokenSuffix_trans prefixSuffix h8
                                                      have eofSuffix : sourceTokenSuffix [eof] afterRun := by
                                                        exact ⟨[], by simp⟩
                                                      exact ⟨tokens, eof, lexResult, eofKind,
                                                        sourceTokenSuffix_trans prefixSuffix eofSuffix⟩
                                              | cons extra rest =>
                                                  simp [parseModuleSource, sourceParserThrow_eq, lexResult,
                                                    moduleResult, pathResult, headerResult,
                                                    importsResult, declarationsResult, runResult,
                                                    expressionResult, depthResult, semicolonResult,
                                                    Bind.bind, Except.bind, Pure.pure, Except.pure] at accepted

/-- Source-span JSON projection used by independent parser/certificate fixtures. -/
def spanToJson (span : SourceLexSpan) : Json :=
  Json.mkObj [
    ("source", Json.str span.sourceName),
    ("start", toJson span.startOffset),
    ("end", toJson span.endOffset),
    ("line", toJson span.startLine),
    ("column", toJson span.startColumn),
    ("end_line", toJson span.endLine),
    ("end_column", toJson span.endColumn)
  ]

/-- Structural JSON projection of v0.1 source types. -/
def sourceTypeToJson : SourceType → Json
  | .rat => Json.mkObj [("tag", Json.str "rat")]
  | .gaussianRat => Json.mkObj [("tag", Json.str "gaussianRat")]
  | .bool => Json.mkObj [("tag", Json.str "bool")]
  | .function domain codomain =>
      Json.mkObj [
        ("tag", Json.str "function"),
        ("domain", sourceTypeToJson domain),
        ("codomain", sourceTypeToJson codomain)
      ]

/-- Structural JSON projection of parsed source expressions, retaining source spans and names. -/
def parsedExprToJson : ParsedExpr → Json
  | .number value span =>
      Json.mkObj [
        ("tag", Json.str "number"),
        ("numerator", Json.str (Int.repr value.num)),
        ("denominator", Json.str (Nat.repr value.den)),
        ("span", spanToJson span)
      ]
  | .boolean value span =>
      Json.mkObj [
        ("tag", Json.str "boolean"),
        ("value", Json.bool value),
        ("span", spanToJson span)
      ]
  | .name name span =>
      Json.mkObj [
        ("tag", Json.str "name"),
        ("name", Json.str name),
        ("span", spanToJson span)
      ]
  | .binary operator left right span =>
      Json.mkObj [
        ("tag", Json.str "binary"),
        ("operator", Json.str operator),
        ("left", parsedExprToJson left),
        ("right", parsedExprToJson right),
        ("span", spanToJson span)
      ]
  | .call function argument span =>
      Json.mkObj [
        ("tag", Json.str "call"),
        ("function", parsedExprToJson function),
        ("argument", parsedExprToJson argument),
        ("span", spanToJson span)
      ]
  | .lambda parameter domain body span =>
      Json.mkObj [
        ("tag", Json.str "lambda"),
        ("parameter", Json.str parameter),
        ("parameter_type", sourceTypeToJson domain),
        ("body", parsedExprToJson body),
        ("span", spanToJson span)
      ]
  | .localLet name declaredType value body span =>
      Json.mkObj [
        ("tag", Json.str "localLet"),
        ("name", Json.str name),
        ("declared_type", sourceTypeToJson declaredType),
        ("value", parsedExprToJson value),
        ("body", parsedExprToJson body),
        ("span", spanToJson span)
      ]

/-- JSON projection for one source import, retaining its original span. -/
def parsedImportToJson (imported : ParsedImport) : Json :=
  Json.mkObj [
    ("module_name", Json.str imported.moduleName),
    ("span", spanToJson imported.span)
  ]

/-- JSON projection for a source declaration before name resolution. -/
def parsedDeclarationToJson : ParsedDeclaration → Json
  | .value name declaredType value span =>
      Json.mkObj [
        ("tag", Json.str "value"),
        ("name", Json.str name),
        ("declared_type", sourceTypeToJson declaredType),
        ("value", parsedExprToJson value),
        ("span", spanToJson span)
      ]
  | .function name parameter parameterType resultType body span =>
      Json.mkObj [
        ("tag", Json.str "function"),
        ("name", Json.str name),
        ("parameter", Json.str parameter),
        ("parameter_type", sourceTypeToJson parameterType),
        ("result_type", sourceTypeToJson resultType),
        ("body", parsedExprToJson body),
        ("span", spanToJson span)
      ]

/-- JSON projection of a complete source module AST. -/
def parsedModuleToJson (module : ParsedModule) : Json :=
  Json.mkObj [
    ("name", Json.str module.name),
    ("imports", Json.arr (module.imports.toArray.map parsedImportToJson)),
    ("declarations",
      Json.arr (module.declarations.toArray.map parsedDeclarationToJson)),
    ("run_expression",
      match module.runExpression with
      | none => Json.null
      | some expression => parsedExprToJson expression),
    ("span", spanToJson module.span)
  ]


end SourceParsing
end Arithion
