import Arithion.ResolverCertificateJson

open Arithion
open Arithion.ResolverCertificateJson

def main (args : List String) : IO Unit := do
  let some validPath := args.head? |
    throw <| IO.userError "expected a valid source-program certificate path"
  let some invalidPath := (args.drop 1).head? |
    throw <| IO.userError "expected a negative source-program certificate path"

  let validRaw ← IO.FS.readFile validPath
  match decodeSourceProgramCertificateWithEvidence validRaw with
  | .error error =>
      throw <| IO.userError s!"valid source-program certificate was rejected: {error}"
  | .ok program =>
      if program.runBinderEntries.length != 2 then
        throw <| IO.userError "source-program fixture did not retain both run-local binders"
      if program.runOccurrences.length != 3 then
        throw <| IO.userError "source-program fixture has an unexpected run-variable occurrence count"
      if program.runTyping.inferredType != .rat then
        throw <| IO.userError "source-program fixture inferred an unexpected run type"
      if program.rootRunType != .rat then
        throw <| IO.userError "source-program fixture records an unexpected run type"
      if program.wholeProgramRunTyping.inferredType != .rat then
        throw <| IO.userError "flattened-program context inferred an unexpected run type"
      let declarationCount :=
        (decodedProgramDeclarations program.typedDeclarations.document).length
      if declarationCount != 25 then
        throw <| IO.userError "source-program fixture did not flatten all 25 reachable declarations"
      IO.println s!"accepted typed source-program certificate: {program.typedDeclarations.document.modules.length} modules, {declarationCount} flattened declarations, {program.runBinderEntries.length} run-local binders, {program.runOccurrences.length} checked run-variable occurrences, result type Rat; whole-program core typing proof retained"

  let invalidRaw ← IO.FS.readFile invalidPath
  match decodeSourceProgramCertificateWithEvidence invalidRaw with
  | .error _ =>
      IO.println "rejected source-program certificate with a forged root-run type"
  | .ok _ =>
      throw <| IO.userError "source-program decoder accepted a forged root-run type"
