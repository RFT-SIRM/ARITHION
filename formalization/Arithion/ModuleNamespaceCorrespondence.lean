import Arithion.ResolverCertificateJson

namespace Arithion
namespace ModuleNamespaceCorrespondence

open ResolverCertificateJson

/--
Resolve a global source spelling in one decoded module namespace.

The candidate set is exactly the local declarations and declarations from
direct imports. Ambiguity is handled by the namespace validity premise in the
soundness/completeness theorems below.
-/
def lookupModuleGlobalName
    (document : DecodedDocument)
    (module : DecodedModule)
    (spelling : String) : Option CertName :=
  match visibleGlobalEntries document.nameTable module spelling with
  | [] => none
  | entry :: _ => some entry.id

/--
Under a valid name table and an unambiguous module namespace, a successful
lookup is equivalent to the existence of that exact visible global entry.
The uniqueness premise makes the result independent of the filtered-list
representative.
-/
theorem lookupModuleGlobalName_eq_some_iff
    {document : DecodedDocument} {module : DecodedModule}
    {spelling : String} {identifier : CertName}
    (nameTableChecked : validNameTable document = true)
    (namespaceChecked :
      validVisibleNamespace document.nameTable module = true) :
    lookupModuleGlobalName document module spelling = some identifier ↔
      ∃ entry,
        entry ∈ visibleGlobalEntries document.nameTable module spelling ∧
        entry.id = identifier := by
  constructor
  · intro resolved
    unfold lookupModuleGlobalName at resolved
    cases candidates :
        visibleGlobalEntries document.nameTable module spelling with
    | nil =>
        simp [candidates] at resolved
    | cons head tail =>
        simp [candidates] at resolved
        exact ⟨head, by simp [candidates], resolved⟩
  · rintro ⟨entry, visible, sameId⟩
    unfold lookupModuleGlobalName
    cases candidates :
        visibleGlobalEntries document.nameTable module spelling with
    | nil =>
        simp [candidates] at visible
    | cons head tail =>
        have headVisible :
            head ∈ visibleGlobalEntries document.nameTable module spelling := by
          simp [candidates]
        have sameEntry :=
          visibleGlobalEntries_atMostOne
            nameTableChecked namespaceChecked headVisible visible
        subst entry
        simp [candidates, sameId]

/--
Every successful module-global lookup is backed by an actual declaration in
the requesting module or one of its direct imports. Its source spelling and
canonical global ID agree with the returned lookup result.
-/
theorem lookupModuleGlobalName_hasDeclarationOrigin
    {document : DecodedDocument} {module : DecodedModule}
    {spelling : String} {identifier : CertName}
    (nameTableChecked : validNameTable document = true)
    (namespaceChecked :
      validVisibleNamespace document.nameTable module = true)
    (resolved :
      lookupModuleGlobalName document module spelling = some identifier) :
    ∃ owner, owner ∈ document.modules ∧
      ∃ declaration, declaration ∈ owner.declarations ∧
        (owner.moduleName = module.moduleName ∨
          owner.moduleName ∈ module.imports) ∧
        (declaration.declarationName == spelling) = true ∧
        declaration.source.name = identifier := by
  obtain ⟨entry, visible, entryId⟩ :=
    (lookupModuleGlobalName_eq_some_iff
      nameTableChecked namespaceChecked).mp resolved
  obtain ⟨owner, ownerMember, declaration, declarationMember,
      entryMatches, ownerScope, spellingMatches⟩ :=
    visibleGlobalEntries_hasDeclarationOrigin nameTableChecked visible
  rcases entryMatches with ⟨_, _, _, _, entryDeclarationId⟩
  exact ⟨owner, ownerMember, declaration, declarationMember, ownerScope,
    spellingMatches, entryDeclarationId.symm.trans entryId⟩

/--
Conversely, every declaration owned by the requesting module or a direct
import is found by its source spelling and returns that declaration's
canonical global ID.
-/
theorem moduleDeclaration_lookupModuleGlobalName
    {document : DecodedDocument}
    {module owner : DecodedModule}
    {declaration : DecodedDeclaration}
    {spelling : String}
    (nameTableChecked : validNameTable document = true)
    (namespaceChecked :
      validVisibleNamespace document.nameTable module = true)
    (ownerMember : owner ∈ document.modules)
    (declarationMember : declaration ∈ owner.declarations)
    (ownerVisible :
      owner.moduleName = module.moduleName ∨
        owner.moduleName ∈ module.imports)
    (sameSpelling : declaration.declarationName = spelling) :
    lookupModuleGlobalName document module spelling =
      some declaration.source.name := by
  obtain ⟨entry, visible, entryMatches⟩ :=
    moduleDeclaration_hasVisibleGlobalEntry
      nameTableChecked ownerMember declarationMember ownerVisible sameSpelling
  rcases entryMatches with ⟨_, _, _, _, entryDeclarationId⟩
  exact (lookupModuleGlobalName_eq_some_iff
    nameTableChecked namespaceChecked).2
      ⟨entry, visible, entryDeclarationId⟩

end ModuleNamespaceCorrespondence
end Arithion
