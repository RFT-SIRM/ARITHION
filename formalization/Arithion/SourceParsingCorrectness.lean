import Lean
import Arithion.SourceParsing

namespace Arithion
namespace SourceParsingCorrectness

open SourceLexing
open SourcePreservation
open SourceParsing

/-- Structural height of a source type, counting each type constructor. -/
def sourceTypeHeight : SourceType → Nat
  | .rat => 1
  | .gaussianRat => 1
  | .bool => 1
  | .function domain codomain =>
      Nat.max (sourceTypeHeight domain) (sourceTypeHeight codomain) + 1

/-- A stable token constructor used to state parser round-trip properties. -/
private def sourceTypeToken (kind : SourceTokenKind) (value : String) :
    SourceToken :=
  {
    kind := kind
    value := value
    span := {
      sourceName := "<type-encoding>"
      startOffset := 0
      endOffset := 0
      startLine := 1
      startColumn := 1
      endLine := 1
      endColumn := 1
    }
  }

@[simp] private theorem sourceTypeToken_kind
    (kind : SourceTokenKind) (value : String) :
    (sourceTypeToken kind value).kind = kind := by
  rfl

@[simp] private theorem sourceTypeToken_value
    (kind : SourceTokenKind) (value : String) :
    (sourceTypeToken kind value).value = value := by
  rfl

/-- Canonical token encoding of the four constructors of the source type grammar. -/
def sourceTypeTokens : SourceType → List SourceToken
  | .rat => [sourceTypeToken .identifier "Rat"]
  | .gaussianRat => [sourceTypeToken .identifier "GaussianRat"]
  | .bool => [sourceTypeToken .identifier "Bool"]
  | .function domain codomain =>
      [sourceTypeToken .identifier "Fn", sourceTypeToken .symbol "("] ++
      sourceTypeTokens domain ++
      [sourceTypeToken .symbol ","] ++
      sourceTypeTokens codomain ++
      [sourceTypeToken .symbol ")"]

private theorem identifierTokenKind_not_ne :
    (SourceTokenKind.identifier != SourceTokenKind.identifier) = false := by
  decide

/--
Consuming a token constructed by sourceTypeToken succeeds exactly when its
kind and spelling match the requested punctuation, preserving the tail.
-/
private theorem symbolTokenKind_beq :
    (SourceTokenKind.symbol == SourceTokenKind.symbol) = true := by
  decide

private theorem expectSymbol_sourceTypeToken
    (value : String) (suffix : List SourceToken) :
    expectSymbol (sourceTypeToken .symbol value :: suffix) value =
      .ok (sourceTypeToken .symbol value, suffix) := by
  simp [expectSymbol, sourceTypeToken, symbolTokenKind_beq,
    Pure.pure, Except.pure]

/--
Append-normal form for the function-type encoding.  Keeping this list shape
explicit makes the two recursive parser calls and the punctuation steps
independent proof obligations.
-/
private theorem sourceTypeTokens_append_function
    (domain codomain : SourceType) (suffix : List SourceToken) :
    sourceTypeTokens (.function domain codomain) ++ suffix =
      sourceTypeToken .identifier "Fn" ::
        sourceTypeToken .symbol "(" ::
          (sourceTypeTokens domain ++
            sourceTypeToken .symbol "," ::
              (sourceTypeTokens codomain ++
                sourceTypeToken .symbol ")" :: suffix)) := by
  simp [sourceTypeTokens, List.append_assoc]

/--
The bounded executable source-type parser accepts the canonical token
encoding of every source type within its recursive depth and fuel limits.
It consumes exactly the encoded type and leaves any token suffix untouched.
-/
theorem parseSourceType_sourceTypeTokens
    (type : SourceType) :
    ∀ (fuel depth : Nat) (suffix : List SourceToken),
      sourceTypeHeight type ≤ fuel →
      depth + sourceTypeHeight type ≤ 129 →
      parseSourceType fuel depth (sourceTypeTokens type ++ suffix) =
        .ok (type, suffix) := by
  induction type with
  | rat =>
      intro fuel depth suffix hFuel hDepth
      cases fuel with
      | zero =>
          change 1 ≤ 0 at hFuel
          omega
      | succ fuel =>
          change depth + 1 ≤ 129 at hDepth
          have hDepthGuard : ¬ depth > 128 := by omega
          simp [sourceTypeTokens, sourceTypeToken, parseSourceType,
            hDepthGuard, identifierTokenKind_not_ne] <;> rfl
  | gaussianRat =>
      intro fuel depth suffix hFuel hDepth
      cases fuel with
      | zero =>
          change 1 ≤ 0 at hFuel
          omega
      | succ fuel =>
          change depth + 1 ≤ 129 at hDepth
          have hDepthGuard : ¬ depth > 128 := by omega
          simp [sourceTypeTokens, sourceTypeToken, parseSourceType,
            hDepthGuard, identifierTokenKind_not_ne] <;> rfl
  | bool =>
      intro fuel depth suffix hFuel hDepth
      cases fuel with
      | zero =>
          change 1 ≤ 0 at hFuel
          omega
      | succ fuel =>
          change depth + 1 ≤ 129 at hDepth
          have hDepthGuard : ¬ depth > 128 := by omega
          simp [sourceTypeTokens, sourceTypeToken, parseSourceType,
            hDepthGuard, identifierTokenKind_not_ne] <;> rfl
  | function domain codomain ihDomain ihCodomain =>
      intro fuel depth suffix hFuel hDepth
      cases fuel with
      | zero =>
          change
            Nat.max (sourceTypeHeight domain) (sourceTypeHeight codomain) + 1
              ≤ 0 at hFuel
          omega
      | succ remainingFuel =>
          change
            Nat.max (sourceTypeHeight domain) (sourceTypeHeight codomain) + 1
              ≤ Nat.succ remainingFuel at hFuel
          change
            depth + (Nat.max (sourceTypeHeight domain)
              (sourceTypeHeight codomain) + 1) ≤ 129 at hDepth
          have hDepthGuard : ¬ depth > 128 := by omega
          have hDomainFuel : sourceTypeHeight domain ≤ remainingFuel := by
            have hMax : sourceTypeHeight domain ≤
                Nat.max (sourceTypeHeight domain) (sourceTypeHeight codomain) :=
              Nat.le_max_left _ _
            omega
          have hCodomainFuel : sourceTypeHeight codomain ≤ remainingFuel := by
            have hMax : sourceTypeHeight codomain ≤
                Nat.max (sourceTypeHeight domain) (sourceTypeHeight codomain) :=
              Nat.le_max_right _ _
            omega
          have hDomainDepth :
              depth + 1 + sourceTypeHeight domain ≤ 129 := by
            have hMax : sourceTypeHeight domain ≤
                Nat.max (sourceTypeHeight domain) (sourceTypeHeight codomain) :=
              Nat.le_max_left _ _
            omega
          have hCodomainDepth :
              depth + 1 + sourceTypeHeight codomain ≤ 129 := by
            have hMax : sourceTypeHeight codomain ≤
                Nat.max (sourceTypeHeight domain) (sourceTypeHeight codomain) :=
              Nat.le_max_right _ _
            omega
          have hOpen :
              expectSymbol
                (sourceTypeToken .symbol "(" ::
                  (sourceTypeTokens domain ++
                    sourceTypeToken .symbol "," ::
                      (sourceTypeTokens codomain ++
                        sourceTypeToken .symbol ")" :: suffix))) "(" =
                .ok
                  (sourceTypeToken .symbol "(",
                    sourceTypeTokens domain ++
                      sourceTypeToken .symbol "," ::
                        (sourceTypeTokens codomain ++
                          sourceTypeToken .symbol ")" :: suffix)) := by
            exact expectSymbol_sourceTypeToken "(" _
          have hDomain :
              parseSourceType remainingFuel (depth + 1)
                  (sourceTypeTokens domain ++
                    sourceTypeToken .symbol "," ::
                      (sourceTypeTokens codomain ++
                        sourceTypeToken .symbol ")" :: suffix)) =
                .ok
                  (domain,
                    sourceTypeToken .symbol "," ::
                      (sourceTypeTokens codomain ++
                        sourceTypeToken .symbol ")" :: suffix)) :=
            ihDomain remainingFuel (depth + 1)
              (sourceTypeToken .symbol "," ::
                (sourceTypeTokens codomain ++
                  sourceTypeToken .symbol ")" :: suffix))
              hDomainFuel hDomainDepth
          have hComma :
              expectSymbol
                (sourceTypeToken .symbol "," ::
                  (sourceTypeTokens codomain ++
                    sourceTypeToken .symbol ")" :: suffix)) "," =
                .ok
                  (sourceTypeToken .symbol ",",
                    sourceTypeTokens codomain ++
                      sourceTypeToken .symbol ")" :: suffix) := by
            exact expectSymbol_sourceTypeToken "," _
          have hCodomain :
              parseSourceType remainingFuel (depth + 1)
                  (sourceTypeTokens codomain ++
                    sourceTypeToken .symbol ")" :: suffix) =
                .ok
                  (codomain, sourceTypeToken .symbol ")" :: suffix) :=
            ihCodomain remainingFuel (depth + 1)
              (sourceTypeToken .symbol ")" :: suffix)
              hCodomainFuel hCodomainDepth
          have hClose :
              expectSymbol (sourceTypeToken .symbol ")" :: suffix) ")" =
                .ok (sourceTypeToken .symbol ")", suffix) := by
            exact expectSymbol_sourceTypeToken ")" _
          rw [sourceTypeTokens_append_function]
          simp [parseSourceType, hDepthGuard, identifierTokenKind_not_ne,
            hOpen, hDomain, hComma, hCodomain, hClose,
            Pure.pure, Bind.bind, Except.pure, Except.bind] <;> rfl

end SourceParsingCorrectness
end Arithion
