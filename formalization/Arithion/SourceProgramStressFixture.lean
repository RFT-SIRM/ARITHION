import Lean
import Arithion.ResolverCertificateJson

open Lean
open Arithion
open Arithion.ResolverCertificateJson

private def checkStressCertificate (index : Nat) (certificate : Json) :
    IO (Nat × Nat × Nat) := do
  let raw := certificate.compress
  match decodeSourceProgramCertificateWithEvidence raw with
  | .error error =>
      throw <| IO.userError s!"source-program stress case {index} was rejected: {error}"
  | .ok program =>
      if program.rootRunType != .rat then
        throw <| IO.userError s!"source-program stress case {index} has a non-Rat root type"
      if program.runTyping.inferredType != .rat then
        throw <| IO.userError s!"source-program stress case {index} has a non-Rat root-context derivation"
      if program.wholeProgramRunTyping.inferredType != .rat then
        throw <| IO.userError s!"source-program stress case {index} has a non-Rat flattened derivation"
      if program.runBinderEntries.length != 3 then
        throw <| IO.userError s!"source-program stress case {index} has an incorrect run-binder count"
      if program.runOccurrences.length < 5 then
        throw <| IO.userError s!"source-program stress case {index} lost run-variable occurrences"
      let modules := program.typedDeclarations.document.modules.length
      let declarations :=
        (decodedProgramDeclarations program.typedDeclarations.document).length
      if modules < 2 || declarations < 2 then
        throw <| IO.userError s!"source-program stress case {index} has an incomplete reachable module graph"
      pure (modules, declarations, program.runOccurrences.length)

def main (args : List String) : IO Unit := do
  let some path := args.head? |
    throw <| IO.userError "expected generated source-program stress fixture path"
  let raw ← IO.FS.readFile path
  let json ←
    match Json.parse raw with
    | .ok value => pure value
    | .error error => throw <| IO.userError s!"invalid source-program stress fixture JSON: {error}"
  let certificates ←
    match json.getArr? with
    | .ok values => pure values
    | .error error => throw <| IO.userError s!"source-program stress fixture must be an array: {error}"
  if certificates.size != 8 then
    throw <| IO.userError s!"expected eight source-program stress cases, got {certificates.size}"
  let mut totalModules := 0
  let mut totalDeclarations := 0
  let mut totalOccurrences := 0
  for index in [:certificates.size] do
    let certificate := certificates[index]!
    let (modules, declarations, occurrences) ←
      checkStressCertificate index certificate
    totalModules := totalModules + modules
    totalDeclarations := totalDeclarations + declarations
    totalOccurrences := totalOccurrences + occurrences
  IO.println s!"Lean checked {certificates.size} generated source programs: {totalModules} reachable modules, {totalDeclarations} flattened declarations, {totalOccurrences} root-run variable occurrences; each retained root and whole-program typing evidence"
