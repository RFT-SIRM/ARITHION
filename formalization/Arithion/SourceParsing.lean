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

/- Token-kind boolean equality agrees with decidable equality. -/
private theorem sourceTokenKind_beq_eq (left right : SourceTokenKind) :
    (left == right) = decide (left = right) := by
  cases left <;> cases right <;> decide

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
          simp [expectKeyword, isMatch, sourceTokenKind_beq_eq, Bool.and_eq_true, Pure.pure, Except.pure]
        rw [parsed] at accepted
        have pairEquality : (head, tail) = (token, remaining) := by
          injection accepted
        have remainingEq : remaining = tail :=
          (congrArg Prod.snd pairEquality).symm
        subst remaining
        exact ⟨[head], by simp⟩
      · simp [expectKeyword, isMatch, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq] at accepted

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
          simp [expectSymbol, isMatch, sourceTokenKind_beq_eq, Bool.and_eq_true, Pure.pure, Except.pure]
        rw [parsed] at accepted
        have pairEquality : (head, tail) = (token, remaining) := by
          injection accepted
        have remainingEq : remaining = tail :=
          (congrArg Prod.snd pairEquality).symm
        subst remaining
        exact ⟨[head], by simp⟩
      · simp [expectSymbol, isMatch, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq] at accepted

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

/-- A successful expression parse leaves an exact suffix of its input.
The three mutually recursive parser stages share one fuel-indexed invariant. -/
private theorem expressionParsers_success_suffix :
    ∀ fuel,
      (∀ depth minimumPrecedence tokens expression remaining,
        parseExpression fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens) ∧
      (∀ depth minimumPrecedence tokens expression remaining,
        parseExpressionPrefix fuel depth minimumPrecedence tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens) ∧
      (∀ depth minimumPrecedence left tokens expression remaining,
        parseExpressionRest fuel depth minimumPrecedence left tokens =
          .ok (expression, remaining) →
        sourceTokenSuffix remaining tokens) := by
  intro fuel
  induction fuel with
  | zero =>
      refine ⟨?_, ?_, ?_⟩
      · intro depth minimumPrecedence tokens expression remaining accepted
        simp [parseExpression, sourceParserThrow_eq, sourceTokenKind_beq_eq, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
      · intro depth minimumPrecedence tokens expression remaining accepted
        simp [parseExpressionPrefix, sourceTokenKind_beq_eq, sourceParserThrow_eq, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
      · intro depth minimumPrecedence left tokens expression remaining accepted
        simp [parseExpressionRest, sourceTokenKind_beq_eq, sourceParserThrow_eq, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
  | succ fuel ih =>
      obtain ⟨ihExpression, ihPrefix, ihRest⟩ := ih
      refine ⟨?_, ?_, ?_⟩
      · intro depth minimumPrecedence tokens expression remaining accepted
        by_cases depthTooLarge : 128 < depth
        · simp [parseExpression, depthTooLarge, sourceParserThrow_eq, sourceTokenKind_beq_eq, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
          cases accepted
        · cases lambdaResult : expectKeyword tokens "lambda" with
          | error lambdaError =>
              cases letResult : expectKeyword tokens "let" with
              | error letError =>
                  cases prefixResult :
                      parseExpressionPrefix fuel depth minimumPrecedence tokens with
                  | error prefixError =>
                      simp [parseExpression, depthTooLarge, lambdaResult, letResult, prefixResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                  | ok prefixPair =>
                      obtain ⟨prefixExpression, prefixRemaining⟩ := prefixPair
                      have parsed :
                          parseExpression (Nat.succ fuel) depth minimumPrecedence tokens =
                            .ok (prefixExpression, prefixRemaining) := by
                        simp [parseExpression, depthTooLarge, lambdaResult, letResult, prefixResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure]
                      rw [parsed] at accepted
                      have resultEquality :
                          (prefixExpression, prefixRemaining) = (expression, remaining) := by
                        injection accepted
                      have remainingEquality : remaining = prefixRemaining :=
                        (congrArg Prod.snd resultEquality).symm
                      subst remaining
                      exact ihPrefix depth minimumPrecedence tokens
                        prefixExpression prefixRemaining prefixResult
              | ok letPair =>
                  obtain ⟨start, afterLet⟩ := letPair
                  cases nameResult : parseIdentifier afterLet with
                  | error nameError =>
                      simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                  | ok nameTriple =>
                      obtain ⟨name, nameSpan, afterName⟩ := nameTriple
                      cases colonResult : expectSymbol afterName ":" with
                      | error colonError =>
                          simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                      | ok colonPair =>
                          obtain ⟨colonToken, afterColon⟩ := colonPair
                          cases typeResult : parseSourceType 128 1 afterColon with
                          | error typeError =>
                              simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, typeResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                          | ok typePair =>
                              obtain ⟨declaredType, afterType⟩ := typePair
                              cases equalsResult : expectSymbol afterType "=" with
                              | error equalsError =>
                                  simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, typeResult, equalsResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                              | ok equalsPair =>
                                  obtain ⟨equalsToken, afterEquals⟩ := equalsPair
                                  cases valueResult :
                                      parseExpression fuel (depth + 1) 0 afterEquals with
                                  | error valueError =>
                                      simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, typeResult, equalsResult, valueResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                  | ok valuePair =>
                                      obtain ⟨valueExpression, afterValue⟩ := valuePair
                                      cases inResult : expectKeyword afterValue "in" with
                                      | error inError =>
                                          simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, typeResult, equalsResult, valueResult, inResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                      | ok inPair =>
                                          obtain ⟨inToken, afterIn⟩ := inPair
                                          cases bodyResult :
                                              parseExpression fuel (depth + 1) 0 afterIn with
                                          | error bodyError =>
                                              simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, typeResult, equalsResult, valueResult, inResult, bodyResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                          | ok bodyPair =>
                                              obtain ⟨bodyExpression, afterBody⟩ := bodyPair
                                              let localExpression :=
                                                ParsedExpr.localLet name declaredType
                                                  valueExpression bodyExpression
                                                  (coverSpan start.span (parsedExprSpan bodyExpression))
                                              cases restResult :
                                                  parseExpressionRest fuel depth minimumPrecedence
                                                    localExpression afterBody with
                                              | error restError =>
                                                  simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, typeResult, equalsResult, valueResult, inResult, bodyResult, restResult, localExpression, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                              | ok restPair =>
                                                  obtain ⟨finalExpression, finalRemaining⟩ := restPair
                                                  have parsed :
                                                      parseExpression (Nat.succ fuel) depth minimumPrecedence tokens =
                                                        .ok (finalExpression, finalRemaining) := by
                                                    simp [parseExpression, depthTooLarge, lambdaResult, letResult, nameResult, colonResult, typeResult, equalsResult, valueResult, inResult, bodyResult, restResult, localExpression, Bind.bind, Except.bind, Pure.pure, Except.pure, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq]
                                                  rw [parsed] at accepted
                                                  have resultEquality :
                                                      (finalExpression, finalRemaining) = (expression, remaining) := by
                                                    injection accepted
                                                  have remainingEquality : remaining = finalRemaining :=
                                                    (congrArg Prod.snd resultEquality).symm
                                                  subst remaining
                                                  have h1 := expectKeyword_success_suffix letResult
                                                  have h2 := expectKeyword_success_suffix letResult
                                                  have h3 := parseIdentifier_success_suffix nameResult
                                                  have h4 := expectSymbol_success_suffix colonResult
                                                  have h5 := parseSourceType_success_suffix 128 1 afterColon declaredType afterType typeResult
                                                  have h6 := expectSymbol_success_suffix equalsResult
                                                  have h7 := ihExpression (depth + 1) 0 afterEquals
                                                    valueExpression afterValue valueResult
                                                  have h8 := expectKeyword_success_suffix inResult
                                                  have h9 := ihExpression (depth + 1) 0 afterIn
                                                    bodyExpression afterBody bodyResult
                                                  have h10 := ihRest depth minimumPrecedence localExpression
                                                    afterBody finalExpression finalRemaining restResult
                                                  exact sourceTokenSuffix_trans h1
                                                    (sourceTokenSuffix_trans h3
                                                      (sourceTokenSuffix_trans h4
                                                        (sourceTokenSuffix_trans h5
                                                          (sourceTokenSuffix_trans h6
                                                            (sourceTokenSuffix_trans h7
                                                              (sourceTokenSuffix_trans h8
                                                                (sourceTokenSuffix_trans h9 h10)))))))
          | ok lambdaPair =>
              obtain ⟨start, afterLambda⟩ := lambdaPair
              cases parameterResult : parseIdentifier afterLambda with
              | error parameterError =>
                  simp [parseExpression, depthTooLarge, lambdaResult, parameterResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
              | ok parameterTriple =>
                  obtain ⟨parameter, parameterSpan, afterParameter⟩ := parameterTriple
                  cases colonResult : expectSymbol afterParameter ":" with
                  | error colonError =>
                      simp [parseExpression, depthTooLarge, lambdaResult, parameterResult, colonResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                  | ok colonPair =>
                      obtain ⟨colonToken, afterColon⟩ := colonPair
                      cases typeResult : parseSourceType 128 1 afterColon with
                      | error typeError =>
                          simp [parseExpression, depthTooLarge, lambdaResult, parameterResult, colonResult, typeResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                      | ok typePair =>
                          obtain ⟨domain, afterDomain⟩ := typePair
                          cases arrowResult : expectSymbol afterDomain "=>" with
                          | error arrowError =>
                              simp [parseExpression, depthTooLarge, lambdaResult, parameterResult, colonResult, typeResult, arrowResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                          | ok arrowPair =>
                              obtain ⟨arrowToken, afterArrow⟩ := arrowPair
                              cases bodyResult :
                                  parseExpression fuel (depth + 1) 0 afterArrow with
                              | error bodyError =>
                                  simp [parseExpression, depthTooLarge, lambdaResult, parameterResult, colonResult, typeResult, arrowResult, bodyResult, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                              | ok bodyPair =>
                                  obtain ⟨bodyExpression, afterBody⟩ := bodyPair
                                  let lambdaExpression := ParsedExpr.lambda parameter domain bodyExpression
                                    (coverSpan start.span (parsedExprSpan bodyExpression))
                                  cases restResult :
                                      parseExpressionRest fuel depth minimumPrecedence
                                        lambdaExpression afterBody with
                                  | error restError =>
                                      simp [parseExpression, depthTooLarge, lambdaResult, parameterResult, colonResult, typeResult, arrowResult, bodyResult, restResult, lambdaExpression, Bind.bind, Except.bind, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                  | ok restPair =>
                                      obtain ⟨finalExpression, finalRemaining⟩ := restPair
                                      have parsed :
                                          parseExpression (Nat.succ fuel) depth minimumPrecedence tokens =
                                            .ok (finalExpression, finalRemaining) := by
                                        simp [parseExpression, depthTooLarge, lambdaResult, parameterResult, colonResult, typeResult, arrowResult, bodyResult, restResult, lambdaExpression, Bind.bind, Except.bind, Pure.pure, Except.pure, sourceTokenKind_beq_eq, Bool.and_eq_true, sourceParserThrow_eq]
                                      rw [parsed] at accepted
                                      have resultEquality :
                                          (finalExpression, finalRemaining) = (expression, remaining) := by
                                        injection accepted
                                      have remainingEquality : remaining = finalRemaining :=
                                        (congrArg Prod.snd resultEquality).symm
                                      subst remaining
                                      have h1 := expectKeyword_success_suffix lambdaResult
                                      have h2 := parseIdentifier_success_suffix parameterResult
                                      have h3 := expectSymbol_success_suffix colonResult
                                      have h4 := parseSourceType_success_suffix 128 1 afterColon domain afterDomain typeResult
                                      have h5 := expectSymbol_success_suffix arrowResult
                                      have h6 := ihExpression (depth + 1) 0 afterArrow
                                        bodyExpression afterBody bodyResult
                                      have h7 := ihRest depth minimumPrecedence lambdaExpression
                                        afterBody finalExpression finalRemaining restResult
                                      exact sourceTokenSuffix_trans h1
                                        (sourceTokenSuffix_trans h2
                                          (sourceTokenSuffix_trans h3
                                            (sourceTokenSuffix_trans h4
                                              (sourceTokenSuffix_trans h5
                                                (sourceTokenSuffix_trans h6 h7)))))
      · intro depth minimumPrecedence tokens expression remaining accepted
        cases tokens with
        | nil =>
            simp [parseExpressionPrefix, sourceTokenKind_beq_eq, sourceParserThrow_eq, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
        | cons token tail =>
            cases token with
            | mk kind value span =>
                cases kind with
                | number =>
                    cases numberResult :
                        parseRationalToken
                          (SourceToken.mk .number value span) false with
                    | error numberError =>
                        simp [parseExpressionPrefix, sourceTokenKind_beq_eq, numberResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                    | ok numberValue =>
                        cases restResult :
                            parseExpressionRest fuel depth minimumPrecedence
                              (ParsedExpr.number numberValue span) tail with
                        | error restError =>
                            simp [parseExpressionPrefix, sourceTokenKind_beq_eq, numberResult, restResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                        | ok restPair =>
                            obtain ⟨finalExpression, finalRemaining⟩ := restPair
                            have parsed :
                                parseExpressionPrefix (Nat.succ fuel) depth minimumPrecedence
                                  (SourceToken.mk .number value span :: tail) =
                                  .ok (finalExpression, finalRemaining) := by
                              simp [parseExpressionPrefix, sourceTokenKind_beq_eq, numberResult, restResult, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                            rw [parsed] at accepted
                            have resultEquality :
                                (finalExpression, finalRemaining) = (expression, remaining) := by
                              injection accepted
                            have remainingEquality : remaining = finalRemaining :=
                              (congrArg Prod.snd resultEquality).symm
                            subst remaining
                            have hHead : sourceTokenSuffix tail
                                (SourceToken.mk .number value span :: tail) := by
                              exact ⟨[SourceToken.mk .number value span], by simp⟩
                            have hRest := ihRest depth minimumPrecedence
                              (ParsedExpr.number numberValue span) tail
                              finalExpression finalRemaining restResult
                            exact sourceTokenSuffix_trans hHead hRest
                | symbol =>
                    by_cases isMinus : value = "-"
                    · cases tail with
                      | nil =>
                          simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, sourceParserThrow_eq, Bind.bind, Except.bind, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
                      | cons numberToken numberTail =>
                          cases numberToken with
                          | mk numberKind numberValue numberSpan =>
                              cases numberKind with
                              | number =>
                                  cases numberResult :
                                      parseRationalToken
                                        (SourceToken.mk .number numberValue numberSpan) true with
                                  | error numberError =>
                                      simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, numberResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                  | ok negativeValue =>
                                      cases restResult :
                                          parseExpressionRest fuel depth minimumPrecedence
                                            (ParsedExpr.number negativeValue
                                              (coverSpan span numberSpan)) numberTail with
                                      | error restError =>
                                          simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, numberResult, restResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                      | ok restPair =>
                                          obtain ⟨finalExpression, finalRemaining⟩ := restPair
                                          have parsed :
                                              parseExpressionPrefix (Nat.succ fuel) depth minimumPrecedence
                                                (SourceToken.mk .symbol value span ::
                                                  SourceToken.mk .number numberValue numberSpan :: numberTail) =
                                                .ok (finalExpression, finalRemaining) := by
                                            simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, numberResult, restResult, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                                          rw [parsed] at accepted
                                          have resultEquality :
                                              (finalExpression, finalRemaining) = (expression, remaining) := by
                                            injection accepted
                                          have remainingEquality : remaining = finalRemaining :=
                                            (congrArg Prod.snd resultEquality).symm
                                          subst remaining
                                          have hHead : sourceTokenSuffix numberTail
                                              (SourceToken.mk .symbol value span ::
                                                SourceToken.mk .number numberValue numberSpan :: numberTail) := by
                                            exact ⟨[SourceToken.mk .symbol value span,
                                              SourceToken.mk .number numberValue numberSpan], by simp⟩
                                          have hRest := ihRest depth minimumPrecedence
                                            (ParsedExpr.number negativeValue
                                              (coverSpan span numberSpan))
                                            numberTail finalExpression finalRemaining restResult
                                          exact sourceTokenSuffix_trans hHead hRest
                              | identifier | symbol | eof =>
                                  simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                    · by_cases isOpen : value = "("
                      · cases innerResult :
                          parseExpression fuel (depth + 1) 0 tail with
                        | error innerError =>
                            simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, isOpen, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                        | ok innerPair =>
                            obtain ⟨innerExpression, afterInner⟩ := innerPair
                            cases closeResult : expectSymbol afterInner ")" with
                            | error closeError =>
                                simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, isOpen, innerResult, closeResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                            | ok closePair =>
                                obtain ⟨closeToken, afterClose⟩ := closePair
                                let groupedExpression := setParsedExprSpan innerExpression
                                  (coverSpan span closeToken.span)
                                cases restResult :
                                    parseExpressionRest fuel depth minimumPrecedence
                                      groupedExpression afterClose with
                                | error restError =>
                                    simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, isOpen, innerResult, closeResult, restResult, groupedExpression, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                                | ok restPair =>
                                    obtain ⟨finalExpression, finalRemaining⟩ := restPair
                                    have parsed :
                                        parseExpressionPrefix (Nat.succ fuel) depth minimumPrecedence
                                          (SourceToken.mk .symbol value span :: tail) =
                                          .ok (finalExpression, finalRemaining) := by
                                      simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, isOpen, innerResult, closeResult, restResult, groupedExpression, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                                    rw [parsed] at accepted
                                    have resultEquality :
                                        (finalExpression, finalRemaining) = (expression, remaining) := by
                                      injection accepted
                                    have remainingEquality : remaining = finalRemaining :=
                                      (congrArg Prod.snd resultEquality).symm
                                    subst remaining
                                    have hHead : sourceTokenSuffix tail
                                        (SourceToken.mk .symbol value span :: tail) := by
                                      exact ⟨[SourceToken.mk .symbol value span], by simp⟩
                                    have hInner := ihExpression (depth + 1) 0 tail
                                      innerExpression afterInner innerResult
                                    have hClose := expectSymbol_success_suffix closeResult
                                    have hRest := ihRest depth minimumPrecedence groupedExpression
                                      afterClose finalExpression finalRemaining restResult
                                    exact sourceTokenSuffix_trans hHead
                                      (sourceTokenSuffix_trans hInner
                                        (sourceTokenSuffix_trans hClose hRest))
                      · simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isMinus, isOpen, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                | identifier =>
                    by_cases isTrue : value = "true"
                    · cases restResult :
                        parseExpressionRest fuel depth minimumPrecedence
                          (ParsedExpr.boolean true span) tail with
                      | error restError =>
                          simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, restResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                      | ok restPair =>
                          obtain ⟨finalExpression, finalRemaining⟩ := restPair
                          have parsed :
                              parseExpressionPrefix (Nat.succ fuel) depth minimumPrecedence
                                (SourceToken.mk .identifier value span :: tail) =
                                .ok (finalExpression, finalRemaining) := by
                            simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, restResult, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                          rw [parsed] at accepted
                          have resultEquality :
                              (finalExpression, finalRemaining) = (expression, remaining) := by
                            injection accepted
                          have remainingEquality : remaining = finalRemaining :=
                            (congrArg Prod.snd resultEquality).symm
                          subst remaining
                          have hHead : sourceTokenSuffix tail
                              (SourceToken.mk .identifier value span :: tail) := by
                            exact ⟨[SourceToken.mk .identifier value span], by simp⟩
                          have hRest := ihRest depth minimumPrecedence
                            (ParsedExpr.boolean true span) tail
                            finalExpression finalRemaining restResult
                          exact sourceTokenSuffix_trans hHead hRest
                    · by_cases isFalse : value = "false"
                      · cases restResult :
                          parseExpressionRest fuel depth minimumPrecedence
                            (ParsedExpr.boolean false span) tail with
                        | error restError =>
                            simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, isFalse, restResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                        | ok restPair =>
                            obtain ⟨finalExpression, finalRemaining⟩ := restPair
                            have parsed :
                                parseExpressionPrefix (Nat.succ fuel) depth minimumPrecedence
                                  (SourceToken.mk .identifier value span :: tail) =
                                  .ok (finalExpression, finalRemaining) := by
                              simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, isFalse, restResult, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                            rw [parsed] at accepted
                            have resultEquality :
                                (finalExpression, finalRemaining) = (expression, remaining) := by
                              injection accepted
                            have remainingEquality : remaining = finalRemaining :=
                              (congrArg Prod.snd resultEquality).symm
                            subst remaining
                            have hHead : sourceTokenSuffix tail
                                (SourceToken.mk .identifier value span :: tail) := by
                              exact ⟨[SourceToken.mk .identifier value span], by simp⟩
                            have hRest := ihRest depth minimumPrecedence
                              (ParsedExpr.boolean false span) tail
                              finalExpression finalRemaining restResult
                            exact sourceTokenSuffix_trans hHead hRest
                      · by_cases isReserved : reservedWords.contains value = true
                        · simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, isFalse, isReserved, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                        · by_cases tooLong : 128 < value.toList.length
                          · simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, isFalse, isReserved, tooLong, sourceParserThrow_eq, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
                          · cases restResult :
                              parseExpressionRest fuel depth minimumPrecedence
                                (ParsedExpr.name value span) tail with
                            | error restError =>
                                simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, isFalse, isReserved, tooLong, restResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                            | ok restPair =>
                                obtain ⟨finalExpression, finalRemaining⟩ := restPair
                                have parsed :
                                    parseExpressionPrefix (Nat.succ fuel) depth minimumPrecedence
                                      (SourceToken.mk .identifier value span :: tail) =
                                      .ok (finalExpression, finalRemaining) := by
                                  simp [parseExpressionPrefix, sourceTokenKind_beq_eq, isTrue, isFalse, isReserved, tooLong, restResult, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                                rw [parsed] at accepted
                                have resultEquality :
                                    (finalExpression, finalRemaining) = (expression, remaining) := by
                                  injection accepted
                                have remainingEquality : remaining = finalRemaining :=
                                  (congrArg Prod.snd resultEquality).symm
                                subst remaining
                                have hHead : sourceTokenSuffix tail
                                    (SourceToken.mk .identifier value span :: tail) := by
                                  exact ⟨[SourceToken.mk .identifier value span], by simp⟩
                                have hRest := ihRest depth minimumPrecedence
                                  (ParsedExpr.name value span) tail
                                  finalExpression finalRemaining restResult
                                exact sourceTokenSuffix_trans hHead hRest
                | eof =>
                    simp [parseExpressionPrefix, sourceTokenKind_beq_eq, sourceParserThrow_eq, Bool.and_eq_true, Pure.pure, Except.pure] at accepted
      · intro depth minimumPrecedence left tokens expression remaining accepted
        cases tokens with
        | nil =>
            have parsed :
                parseExpressionRest (Nat.succ fuel) depth minimumPrecedence left [] =
                  .ok (left, []) := by
              simp [parseExpressionRest, sourceTokenKind_beq_eq, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
            rw [parsed] at accepted
            have resultEquality : (left, []) = (expression, remaining) := by
              injection accepted
            have remainingEquality : remaining = [] :=
              (congrArg Prod.snd resultEquality).symm
            subst remaining
            exact ⟨[], by simp⟩
        | cons token tail =>
            by_cases isCall :
                (token.kind == .symbol && token.value == "(" &&
                  minimumPrecedence <= 30) = true
            · cases argumentResult :
                parseExpression fuel (depth + 1) 0 tail with
              | error argumentError =>
                  simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, argumentResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
              | ok argumentPair =>
                  obtain ⟨argument, afterArgument⟩ := argumentPair
                  cases closeResult : expectSymbol afterArgument ")" with
                  | error closeError =>
                      simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, argumentResult, closeResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                  | ok closePair =>
                      obtain ⟨closeToken, afterClose⟩ := closePair
                      let called := ParsedExpr.call left argument
                        (coverSpan (parsedExprSpan left) closeToken.span)
                      cases restResult :
                          parseExpressionRest fuel depth minimumPrecedence called afterClose with
                      | error restError =>
                          simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, argumentResult, closeResult, restResult, called, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                      | ok restPair =>
                          obtain ⟨finalExpression, finalRemaining⟩ := restPair
                          have parsed :
                              parseExpressionRest (Nat.succ fuel) depth minimumPrecedence
                                left (token :: tail) =
                                .ok (finalExpression, finalRemaining) := by
                            simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, argumentResult, closeResult, restResult, called, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                          rw [parsed] at accepted
                          have resultEquality :
                              (finalExpression, finalRemaining) = (expression, remaining) := by
                            injection accepted
                          have remainingEquality : remaining = finalRemaining :=
                            (congrArg Prod.snd resultEquality).symm
                          subst remaining
                          have hHead : sourceTokenSuffix tail (token :: tail) := by
                            exact ⟨[token], by simp⟩
                          have hArgument := ihExpression (depth + 1) 0 tail
                            argument afterArgument argumentResult
                          have hClose := expectSymbol_success_suffix closeResult
                          have hRest := ihRest depth minimumPrecedence called
                            afterClose finalExpression finalRemaining restResult
                          exact sourceTokenSuffix_trans hHead
                            (sourceTokenSuffix_trans hArgument
                              (sourceTokenSuffix_trans hClose hRest))
            · cases operatorResult : operatorPrecedence token with
              | none =>
                  have parsed :
                      parseExpressionRest (Nat.succ fuel) depth minimumPrecedence
                        left (token :: tail) = .ok (left, token :: tail) := by
                    simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, operatorResult, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                  rw [parsed] at accepted
                  have resultEquality : (left, token :: tail) = (expression, remaining) := by
                    injection accepted
                  have remainingEquality : remaining = token :: tail :=
                    (congrArg Prod.snd resultEquality).symm
                  subst remaining
                  exact ⟨[], by simp⟩
              | some precedence =>
                  by_cases operatorAllowed : precedence >= minimumPrecedence
                  · cases rightResult :
                      parseExpression fuel (depth + 1) (precedence + 1) tail with
                    | error rightError =>
                        simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, operatorResult, operatorAllowed, rightResult, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                    | ok rightPair =>
                        obtain ⟨rightExpression, afterRight⟩ := rightPair
                        let combined := ParsedExpr.binary token.value left rightExpression
                          (coverSpan (parsedExprSpan left) (parsedExprSpan rightExpression))
                        cases restResult :
                            parseExpressionRest fuel depth minimumPrecedence combined afterRight with
                        | error restError =>
                            simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, operatorResult, operatorAllowed, rightResult, restResult, combined, Bind.bind, Except.bind, Bool.and_eq_true, sourceParserThrow_eq, Pure.pure, Except.pure] at accepted
                        | ok restPair =>
                            obtain ⟨finalExpression, finalRemaining⟩ := restPair
                            have parsed :
                                parseExpressionRest (Nat.succ fuel) depth minimumPrecedence
                                  left (token :: tail) =
                                  .ok (finalExpression, finalRemaining) := by
                              simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, operatorResult, operatorAllowed, rightResult, restResult, combined, Bind.bind, Except.bind, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                            rw [parsed] at accepted
                            have resultEquality :
                                (finalExpression, finalRemaining) = (expression, remaining) := by
                              injection accepted
                            have remainingEquality : remaining = finalRemaining :=
                              (congrArg Prod.snd resultEquality).symm
                            subst remaining
                            have hHead : sourceTokenSuffix tail (token :: tail) := by
                              exact ⟨[token], by simp⟩
                            have hRight := ihExpression (depth + 1) (precedence + 1)
                              tail rightExpression afterRight rightResult
                            have hRest := ihRest depth minimumPrecedence combined
                              afterRight finalExpression finalRemaining restResult
                            exact sourceTokenSuffix_trans hHead
                              (sourceTokenSuffix_trans hRight hRest)
                  · have parsed :
                        parseExpressionRest (Nat.succ fuel) depth minimumPrecedence
                          left (token :: tail) = .ok (left, token :: tail) := by
                      simp [parseExpressionRest, sourceTokenKind_beq_eq, isCall, operatorResult, operatorAllowed, Pure.pure, Except.pure, Bool.and_eq_true, sourceParserThrow_eq]
                    rw [parsed] at accepted
                    have resultEquality : (left, token :: tail) = (expression, remaining) := by
                      injection accepted
                    have remainingEquality : remaining = token :: tail :=
                      (congrArg Prod.snd resultEquality).symm
                    subst remaining
                    exact ⟨[], by simp⟩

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
