import Arithion.SourceParsing

namespace Arithion
namespace SourceParsingSoundness

open SourceLexing
open SourcePreservation
open SourceParsing

private def tokenKindLabel : SourceTokenKind → String
  | .identifier => "identifier"
  | .number => "number"
  | .symbol => "symbol"
  | .eof => "eof"

private def tokenShape (token : SourceToken) : String × String :=
  (tokenKindLabel token.kind, token.value)

private def tokenShapes (tokens : List SourceToken) : List (String × String) :=
  tokens.map tokenShape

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

/-- Canonical token-class/spelling sequence for the bounded source type grammar. -/
def sourceTypeShapes : SourceType → List (String × String)
  | .rat => [("identifier", "Rat")]
  | .gaussianRat => [("identifier", "GaussianRat")]
  | .bool => [("identifier", "Bool")]
  | .function domain codomain =>
      [("identifier", "Fn"), ("symbol", "(")] ++
        sourceTypeShapes domain ++
        [("symbol", ",")] ++
        sourceTypeShapes codomain ++
        [("symbol", ")")]

/-- A successful symbol check consumes exactly the matching first token. -/
private theorem expectSymbol_success_shapes
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : expectSymbol tokens value = .ok (token, remaining)) :
    tokenShapes tokens = [("symbol", value)] ++ tokenShapes remaining := by
  cases tokens with
  | nil =>
      simp [expectSymbol] at accepted
  | cons head tail =>
      cases head with
      | mk kind headValue span =>
          cases kind with
          | identifier =>
              have kindMismatch :
                  (SourceTokenKind.identifier == SourceTokenKind.symbol) = false := by
                decide
              simp [expectSymbol, kindMismatch] at accepted
          | number =>
              have kindMismatch :
                  (SourceTokenKind.number == SourceTokenKind.symbol) = false := by
                decide
              simp [expectSymbol, kindMismatch] at accepted
          | eof =>
              have kindMismatch :
                  (SourceTokenKind.eof == SourceTokenKind.symbol) = false := by
                decide
              simp [expectSymbol, kindMismatch] at accepted
          | symbol =>
              have kindMatch :
                  (SourceTokenKind.symbol == SourceTokenKind.symbol) = true := by
                decide
              cases valueMatches : (headValue == value) with
              | false =>
                  simp [expectSymbol, kindMatch, valueMatches] at accepted
              | true =>
                  have parsed :
                      expectSymbol
                        (SourceToken.mk .symbol headValue span :: tail) value =
                        .ok (SourceToken.mk .symbol headValue span, tail) := by
                    simp [expectSymbol, kindMatch, valueMatches,
                      Pure.pure, Except.pure]
                  rw [parsed] at accepted
                  have pairEquality :
                      (SourceToken.mk .symbol headValue span, tail) =
                        (token, remaining) := by
                    injection accepted
                  cases pairEquality
                  have valueEquality : headValue = value := by
                    simpa using valueMatches
                  simp [tokenShapes, tokenShape, tokenKindLabel, valueEquality]

/-- A successful keyword check consumes exactly the matching identifier token. -/
private theorem expectKeyword_success_shapes
    {tokens : List SourceToken} {value : String}
    {token : SourceToken} {remaining : List SourceToken}
    (accepted : expectKeyword tokens value = .ok (token, remaining)) :
    tokenShapes tokens = [("identifier", value)] ++ tokenShapes remaining := by
  cases tokens with
  | nil =>
      simp [expectKeyword] at accepted
  | cons head tail =>
      cases head with
      | mk kind headValue span =>
          cases kind with
          | number =>
              have kindMismatch :
                  (SourceTokenKind.number == SourceTokenKind.identifier) = false := by
                decide
              simp [expectKeyword, kindMismatch] at accepted
          | symbol =>
              have kindMismatch :
                  (SourceTokenKind.symbol == SourceTokenKind.identifier) = false := by
                decide
              simp [expectKeyword, kindMismatch] at accepted
          | eof =>
              have kindMismatch :
                  (SourceTokenKind.eof == SourceTokenKind.identifier) = false := by
                decide
              simp [expectKeyword, kindMismatch] at accepted
          | identifier =>
              have kindMatch :
                  (SourceTokenKind.identifier == SourceTokenKind.identifier) = true := by
                decide
              cases valueMatches : (headValue == value) with
              | false =>
                  simp [expectKeyword, kindMatch, valueMatches] at accepted
              | true =>
                  have parsed :
                      expectKeyword
                        (SourceToken.mk .identifier headValue span :: tail) value =
                        .ok (SourceToken.mk .identifier headValue span, tail) := by
                    simp [expectKeyword, kindMatch, valueMatches,
                      Pure.pure, Except.pure]
                  rw [parsed] at accepted
                  have pairEquality :
                      (SourceToken.mk .identifier headValue span, tail) =
                        (token, remaining) := by
                    injection accepted
                  cases pairEquality
                  have valueEquality : headValue = value := by
                    simpa using valueMatches
                  simp [tokenShapes, tokenShape, tokenKindLabel, valueEquality]

/--
Every successful bounded source-type parse consumes exactly the token shape
of the returned type and leaves the reported suffix unchanged. The input is
an arbitrary token stream; it need not have been generated by the lexer.
-/
theorem parseSourceType_success_shapes :
    ∀ (fuel depth : Nat) (tokens : List SourceToken)
      (type : SourceType) (remaining : List SourceToken),
      parseSourceType fuel depth tokens = .ok (type, remaining) →
      tokenShapes tokens = sourceTypeShapes type ++ tokenShapes remaining := by
  intro fuel
  induction fuel with
  | zero =>
      intro depth tokens type remaining accepted
      by_cases depthTooLarge : 128 < depth
      · simp [parseSourceType, depthTooLarge, Bind.bind, Except.bind] at accepted
      · simp [parseSourceType, depthTooLarge, sourceParserThrow_eq,
              Bind.bind, Except.bind] at accepted
  | succ fuel ih =>
      intro depth tokens type remaining accepted
      by_cases depthTooLarge : 128 < depth
      · simp [parseSourceType, depthTooLarge,
          Bind.bind, Pure.pure, Except.bind, Except.pure] at accepted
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
                    simp [parseSourceType, depthTooLarge, kindMismatch,
                      Bind.bind, Pure.pure, Except.bind, Except.pure] at accepted
                | symbol =>
                    have kindMismatch :
                        (SourceTokenKind.symbol != SourceTokenKind.identifier) = true := by
                      decide
                    simp [parseSourceType, depthTooLarge, kindMismatch,
                      Bind.bind, Pure.pure, Except.bind, Except.pure] at accepted
                | eof =>
                    have kindMismatch :
                        (SourceTokenKind.eof != SourceTokenKind.identifier) = true := by
                      decide
                    simp [parseSourceType, depthTooLarge, kindMismatch,
                      Bind.bind, Pure.pure, Except.bind, Except.pure] at accepted
                | identifier =>
                    have kindMatch :
                        (SourceTokenKind.identifier != SourceTokenKind.identifier) = false := by
                      decide
                    by_cases isRat : value = "Rat"
                    · have parsed :
                          parseSourceType (Nat.succ fuel) depth
                            (SourceToken.mk .identifier value span :: tail) =
                            .ok (.rat, tail) := by
                        simp [parseSourceType, depthTooLarge, kindMatch, isRat, Pure.pure, Except.pure]
                      rw [parsed] at accepted
                      have pairEquality : (.rat, tail) = (type, remaining) := by
                        injection accepted
                      cases pairEquality
                      simp [tokenShapes, tokenShape, tokenKindLabel, sourceTypeShapes, isRat]
                    · by_cases isGaussian : value = "GaussianRat"
                      · have parsed :
                            parseSourceType (Nat.succ fuel) depth
                              (SourceToken.mk .identifier value span :: tail) =
                              .ok (.gaussianRat, tail) := by
                          simp [parseSourceType, depthTooLarge, kindMatch, isGaussian, Pure.pure, Except.pure]
                        rw [parsed] at accepted
                        have pairEquality : (.gaussianRat, tail) = (type, remaining) := by
                          injection accepted
                        cases pairEquality
                        simp [tokenShapes, tokenShape, tokenKindLabel, sourceTypeShapes, isGaussian]
                      · by_cases isBool : value = "Bool"
                        · have parsed :
                              parseSourceType (Nat.succ fuel) depth
                                (SourceToken.mk .identifier value span :: tail) =
                                .ok (.bool, tail) := by
                            simp [parseSourceType, depthTooLarge, kindMatch, isBool, Pure.pure, Except.pure]
                          rw [parsed] at accepted
                          have pairEquality : (.bool, tail) = (type, remaining) := by
                            injection accepted
                          cases pairEquality
                          simp [tokenShapes, tokenShape, tokenKindLabel, sourceTypeShapes, isBool]
                        · by_cases isFunction : value = "Fn"
                          · cases openResult : expectSymbol tail "(" with
                            | error error =>
                                simp [parseSourceType, depthTooLarge, kindMatch, isFunction, openResult, Bind.bind, Except.bind] at accepted
                            | ok openPair =>
                                obtain ⟨openToken, afterOpen⟩ := openPair
                                cases domainResult :
                                    parseSourceType fuel (depth + 1) afterOpen with
                                | error error =>
                                    simp [parseSourceType, depthTooLarge, kindMatch, isFunction, openResult, domainResult, Bind.bind, Except.bind] at accepted
                                | ok domainPair =>
                                    obtain ⟨domain, afterDomain⟩ := domainPair
                                    cases commaResult : expectSymbol afterDomain "," with
                                    | error error =>
                                        simp [parseSourceType, depthTooLarge, kindMatch, isFunction, openResult, domainResult, commaResult, Bind.bind, Except.bind] at accepted
                                    | ok commaPair =>
                                        obtain ⟨commaToken, afterComma⟩ := commaPair
                                        cases codomainResult :
                                            parseSourceType fuel (depth + 1) afterComma with
                                        | error error =>
                                            simp [parseSourceType, depthTooLarge, kindMatch, isFunction, openResult, domainResult, commaResult, codomainResult, Bind.bind, Except.bind] at accepted
                                        | ok codomainPair =>
                                            obtain ⟨codomain, afterCodomain⟩ := codomainPair
                                            cases closeResult :
                                                expectSymbol afterCodomain ")" with
                                            | error error =>
                                                simp [parseSourceType, depthTooLarge, kindMatch, isFunction, openResult, domainResult, commaResult, codomainResult, closeResult, Bind.bind, Except.bind] at accepted
                                            | ok closePair =>
                                                obtain ⟨closeToken, afterClose⟩ := closePair
                                                have parsed :
                                                    parseSourceType (Nat.succ fuel) depth
                                                      (SourceToken.mk .identifier value span :: tail) =
                                                      .ok (.function domain codomain, afterClose) := by
                                                  simp [parseSourceType, depthTooLarge, kindMatch, isFunction, openResult, domainResult, commaResult, codomainResult, closeResult, Bind.bind, Pure.pure, Except.bind, Except.pure]
                                                rw [parsed] at accepted
                                                have pairEquality :
                                                    (.function domain codomain, afterClose) =
                                                      (type, remaining) := by
                                                  injection accepted
                                                cases pairEquality
                                                have openShapes :=
                                                  expectSymbol_success_shapes openResult
                                                have domainShapes :=
                                                  ih (depth + 1) afterOpen domain afterDomain domainResult
                                                have commaShapes :=
                                                  expectSymbol_success_shapes commaResult
                                                have codomainShapes :=
                                                  ih (depth + 1) afterComma codomain afterCodomain codomainResult
                                                have closeShapes :=
                                                  expectSymbol_success_shapes closeResult
                                                have headShape :
                                                    tokenShape
                                                      (SourceToken.mk .identifier value span) =
                                                      ("identifier", "Fn") := by
                                                  simp [tokenShape, tokenKindLabel, isFunction]
                                                calc
                                                  tokenShapes
                                                      (SourceToken.mk .identifier value span :: tail) =
                                                    tokenShape
                                                      (SourceToken.mk .identifier value span) ::
                                                      tokenShapes tail := rfl
                                                  _ = ("identifier", "Fn") :: tokenShapes tail := by
                                                    rw [headShape]
                                                  _ = ("identifier", "Fn") ::
                                                      ("symbol", "(") :: tokenShapes afterOpen := by
                                                    rw [openShapes]
                                                    simp
                                                  _ = ("identifier", "Fn") ::
                                                      ("symbol", "(") ::
                                                        (sourceTypeShapes domain ++
                                                          tokenShapes afterDomain) := by
                                                    rw [domainShapes]
                                                  _ = ("identifier", "Fn") ::
                                                      ("symbol", "(") ::
                                                        sourceTypeShapes domain ++
                                                          ("symbol", ",") ::
                                                            tokenShapes afterComma := by
                                                    rw [commaShapes]
                                                    simp
                                                  _ = ("identifier", "Fn") ::
                                                      ("symbol", "(") ::
                                                        sourceTypeShapes domain ++
                                                          ("symbol", ",") ::
                                                            (sourceTypeShapes codomain ++
                                                              tokenShapes afterCodomain) := by
                                                    rw [codomainShapes]
                                                  _ = ("identifier", "Fn") ::
                                                      ("symbol", "(") ::
                                                        sourceTypeShapes domain ++
                                                          ("symbol", ",") ::
                                                            sourceTypeShapes codomain ++
                                                              ("symbol", ")") ::
                                                                tokenShapes remaining := by
                                                    rw [closeShapes]
                                                    simp [List.append_assoc]
                                                  _ = sourceTypeShapes
                                                        (.function domain codomain) ++
                                                          tokenShapes remaining := by
                                                    simp [sourceTypeShapes, List.append_assoc]
                          · simp [parseSourceType, depthTooLarge, kindMatch, sourceParserThrow_eq,
                              Bind.bind, Except.bind] at accepted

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


end SourceParsingSoundness
end Arithion
