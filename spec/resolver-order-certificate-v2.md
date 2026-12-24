# Resolver-order certificate v2

## Purpose and compatibility

Version 2 extends resolver-order certificate v1 with source identifier spellings.
It is intentionally not accepted by a v1 decoder, and the v2 decoder rejects
version 1. The v1 specification remains the frozen description of the old format.

The certificate describes the reachable module graph, global declaration IDs,
lexical binder IDs, local dependency edges, and dependency order. It is not a
type-checking or execution certificate. The Python compiler still performs
elaboration and core type checking independently.

## Identifier records

Global name-table entries keep the v1 shape. Their source spelling is the
declaration field, which must be a valid language identifier.

Binder entries add a required spelling field containing the exact source
identifier used by that function parameter, lambda parameter, or local-let
binder. The structural path and numeric ID assignments are unchanged.

Every variable expression adds a required spelling field alongside its
numeric name ID. The spelling is the source identifier token represented by
that occurrence. Unknown fields and missing spelling fields are rejected.

The identifier grammar is the language v0.1 ASCII form:
[A-Za-z_][A-Za-z0-9_]{0,127}, excluding the reserved words
module, import, let, fn, run, lambda, in, true, and false.

## Canonical name-table ID allocation

Global name-table entries are ordered by the tuple
`(module path, declaration spelling)`. Their IDs are the initial contiguous
range `0 .. global_count - 1`.

Lexical binder entries follow all global entries. They are ordered by
`(module path, declaration spelling, structural binder path)`; their IDs are
the contiguous suffix `global_count .. name_table_length - 1`. Structural
binder paths are compared lexicographically by path segment.

The Lean decoder checks the canonical table ordering. The theorem
`validNameTable_canonicalIdSequences` extracts the stronger ID allocation
contract from an accepted name table: the sorted global entries map to
`List.range global_count`, and the sorted binder entries map to the remainder
of the contiguous ID range. This theorem characterizes the decoded Lean model;
the separate Python regression checks that the exporter follows the same
ordering for a multi-module source graph.

## Module declaration and namespace correspondence

The accepted Lean name table is required to satisfy
`validGlobalNameTableCorrespondence`. The theorem
`validNameTable_globalEntryCorrespondence` proves both directions:

- Every global name-table entry has an origin in a decoded module declaration.
- Every decoded module declaration has a matching global entry carrying its
  exact numeric declaration ID.

Global-key uniqueness strengthens the second direction to exactly one entry:
`validNameTable_globalEntry_unique`.

For a requesting module and source spelling, the theorems
`visibleGlobalEntries_hasDeclarationOrigin` and
`moduleDeclaration_hasVisibleGlobalEntry` establish that the visible candidate
list consists exactly of declarations owned by the requesting module or one of
its direct imports with that spelling. Together with
`visibleGlobalEntries_atMostOne`, this proves that the decoded namespace has
at most one global candidate and that each local/direct-import declaration is
represented by that candidate.

A Python regression exercises the actual `_build_symbols` and
`_build_namespaces` functions over the multi-module fixture, checking exact
local/direct-import membership and exclusion of transitive declarations. This
is implementation regression evidence, not a proof of Python correctness for
all source inputs. Parser-to-AST and Python namespace-to-Lean correspondence
remain open.

## Lexical binder path and ID correspondence

For each decoded declaration, the Lean model extracts structural binder sites
from its resolved expression:

- A top-level function parameter uses `function_parameter`; its body begins
  at `function_body`.
- A lambda parameter uses `lambda_parameter`; its body continues at
  `lambda_body`.
- A non-recursive local-let binder uses `let_name`; its value and body
  continue at `let_value` and `let_body`.
- Binary operands continue at `left` and `right`; call operands continue at
  `function` and `argument`. Literal and variable nodes introduce no binder.

The accepted name table requires `validBinderNameTableCorrespondence`.
The theorem `validNameTable_binderKeyCorrespondence` proves exact membership
equality in both directions between `binderNameKeys` and
`structuralBinderKeys`, and proves that `binderNameSiteKeys` is duplicate-free.
Each full key contains the module path, declaration spelling, structural path,
and numeric binder ID. Thus an accepted table has exactly one record for each
decoded structural binder site.

A Python regression independently runs the real parser/module loader and
`_collect_declaration_binders`, then compares its complete path-to-source-
spelling mapping with the certificate binder table on the multi-module fixture.
This is fixture-level implementation agreement, not universal correctness of
Python parsing or AST construction.

## Proof-carrying variable occurrence evidence

`decodeResolverOrderDocumentWithOccurrences` preserves the variable-use
evidence that the v2 decoder checks. It returns the decoded document together
with one `ResolvedVariableOccurrence` record for every variable node visited
while validating declaration expressions. Each record contains:

- the owning module and declaration;
- the structural expression path;
- the exact source spelling and supplied numeric identifier;
- the nearest-first lexical environment;
- the visible global IDs filtered for that spelling and module namespace;
- a Lean proof of `SourceNameResolution` for those exact inputs.

The theorem `resolvedVariableOccurrence_resolves` derives that re-running
`resolveSourceName` on the recorded spelling and environments returns exactly
the supplied numeric ID. The original `decodeResolverOrderDocument` API remains
backward-compatible and discards the optional evidence list after validation.
The Lean CI fixture runner now invokes the evidence-returning API for both the
fixed one-module fixture and the Python-generated multi-module fixture.

This closes the gap between a validator that merely accepts or rejects a
variable-use record and an inspectable, proof-carrying Lean result. It does not
yet prove that Python's parser AST is equal to the decoded expression tree for
all source programs; the nested-shadowing Python regression is finite
implementation evidence for that separate boundary.

## Decoded-expression occurrence path/ID correspondence

The decoder does not rely solely on the JSON traversal to enumerate variable
uses. It independently projects variable nodes from each decoded
`SourceExpr` with `sourceExpressionVariableKeys`, retaining structural child
labels and source name IDs.

`decodedDocumentVariableKeys` prefixes each key with its owning module and
declaration. `resolvedVariableOccurrenceKeys` extracts the corresponding
ordered keys from the proof-carrying JSON validation results. Before a
certificate is accepted, `validateSourceNameResolution` checks exact list
equality between these sequences. The equality is order-sensitive and
multiplicity-sensitive; it detects missing, extra, duplicated, or misrouted
variable occurrences, not only mismatched IDs.

The result is retained in `ValidatedVariableOccurrences`. Its theorem
`validatedVariableOccurrences_pathIdCorrespondence` exposes the equality as
a reusable Lean proposition. The evidence-returning decoder is
`decodeResolverOrderDocumentWithEvidence`; the previous list-returning API
and original document-only decoder remain available.

The Lean fixture runner exercises this correspondence on both the fixed
one-module fixture and the generated three-module fixture, in addition to the
nested shadowing regression for the Python exporter.

This proves consistency between the raw JSON traversal and the decoded Lean
`SourceExpr` representation for accepted certificates. It does not prove that
the Python parser constructs the same expression tree for arbitrary source
text.

## Optional proof-carrying source declaration typing

The resolver-only v2 wire format and decoder APIs remain unchanged. The
additional Lean entry point `decodeTypedResolverOrderDocumentWithEvidence`
first performs all existing canonical JSON, name-table, module graph,
dependency-order, namespace, and variable-occurrence checks. It then checks
every module's certified declaration sequence with
`SourcePreservation.checkSourceDeclarationsTyped`.

The initial type context contains exactly the module's already validated
direct-import global IDs and the declared source types associated with those
IDs. Each module's declarations are checked in certified dependency order:
an initializer must have the declaration's annotated type before the local
identifier is inserted into the context. Type inference covers rational and
Boolean literals, variables, rational/Gaussian-rational arithmetic,
same-type equality over Rat, GaussianRat, and Bool, function abstractions and
applications, and non-recursive local lets. Each successful inference result
contains a `SourceHasType` derivation. The declaration checker soundness
theorem builds `SourceDeclarationsTyped`, and
`validModuleDeclarationTyping_sound` packages the evidence for every decoded
module in `ValidatedModuleTyping`. The returned `TypedDecodedDocument` retains
both this type evidence and the base decoder's exact variable-occurrence
path/ID correspondence evidence.

The original `decodeResolverOrderDocument`,
`decodeResolverOrderDocumentWithOccurrences`, and
`decodeResolverOrderDocumentWithEvidence` remain resolver-only APIs. This
separation preserves clients that require structural resolver validation
without requiring source-type validation.

This does not yet certify a complete source program. Resolver certificate v2
does not serialize the root module's `run` expression, so the typed decoder
checks declarations only. It also proves properties of the decoded Lean model;
it does not prove that the Python parser or exporter produces that model for
every source string, and it does not establish runtime or denotational
preservation.

## Independent Python AST/exporter correspondence regression

The test `test_independent_ast_projection_matches_every_serialized_source_record`
parses a deterministic multi-module fixture directly with `parse_module`. Its
oracle is implemented in the test suite and does not call the exporter's
`_expression_record`, `_collect_expression_binders`, or compiler namespace
helpers. It independently derives:

- reachable module order and direct-import namespaces;
- sorted global declaration IDs and lexical binder IDs/path/spelling records;
- source type records, including nested function types;
- complete expression records, including nearest-scope identifier resolution;
- declaration records, dependency edges, and ordered-declaration metadata.

The fixture covers the seven expression node classes in the bounded grammar:
rational literals, booleans, variable names, all three binary operators,
one-argument calls, lambdas, and non-recursive local lets. It also covers the
four source type forms: Rat, GaussianRat, Bool, and nested Fn types. The source
map includes an unreachable module to ensure it is omitted from the reachable
certificate. The root has a final run expression; the test checks that the
parser retains and resolves it, but v2 does not serialize that expression.

CI generates a certificate from this same source fixture and passes it through
the Lean decoder. Together with the existing path/ID theorem, this checks the
finite chain Python AST projection → exported JSON → Lean-decoded SourceExpr.
The test is deterministic finite evidence; it is not a proof that the Python
parser implements the grammar correctly for every possible source string.

The expanded graph has four reachable modules:
`deep.base → extra.gauss → app.main`, with `arith.base` also imported directly
by the root. The oracle checks that `deepValue` is visible in `extra.gauss`
but is not re-exported into `app.main`, while `inherited` is visible there as
a direct export of `extra.gauss`. It also checks explicit parser AST shapes
for left-associative addition, multiplication precedence, parenthesized
grouping, nested calls, nested lambda/local-let shadowing, lambda inside let,
and boolean equality nesting. Repeated `x` binders at different lambda and
local-let structural paths are asserted to have distinct canonical IDs.

## Lean name-resolution checks

After structural decoding, the Lean consumer checks each declaration expression:

1. A variable whose spelling matches a lexical binder must carry the ID of the
   nearest such binder. Lexical scope is traversed from innermost to outermost.
2. Otherwise the spelling must identify exactly one global declaration in the
   current module or one of its direct imports, and the numeric ID must match it.
3. Unresolved names, ambiguous direct-import names, and local declarations that
   shadow direct-import names are rejected.
4. Function parameters, lambda parameters, and local-let binders must match the
   binder-table ID associated with their exact structural path.
5. The ordered declaration copy must be identical to the declared copy,
   including source spelling records.

For each module, `external_names` is the concatenation of the global IDs
exported by its direct imports. Import paths are ordered lexicographically;
within each imported module, global declarations are ordered by declaration
spelling. The decoder checks exact sequence equality with this projection:
`validModuleRecords_directImportProjection` exposes that accepted module
records satisfy it. The projection does not traverse transitive imports, so a
declaration exported only by an imported module's own dependency is not
re-exported.


The decoder also keeps the v1 checks for canonical IDs, exact import visibility,
dependency edges, topological order, bounded canonical JSON, canonical rational
values, and exact fields/tags.

The Lean formalization also defines `NearestLexicalBinding`, `SourceNameResolution`,
and the shared executable `resolveSourceName` used by the JSON decoder.
Soundness and completeness theorems connect nearest-binder and global resolution
to their relations; `sourceNameIdMatches_sound` proves that an accepted numeric
ID satisfies the relation.

The executable `visibleGlobalEntry` filter checks global declaration kind, exact
source spelling, and current-module/direct-import visibility. The theorem
`mem_visibleGlobalEntries_iff` and its projection theorems characterize its
results. The additional theorem `validNameTable_globalKeys_nodup` exposes the
global-key uniqueness invariant of an accepted name table. The theorem
`visibleGlobalEntries_atMostOne` combines that invariant with
`validVisibleNamespace`: two returned entries with the same spelling must be
the same entry. Its proof covers same-module candidates through unique
(module, declaration) keys, local/import candidates through the no-shadowing
condition, and imported/imported candidates through imported-name nodup.

This is a theorem about the decoded Lean data model and its acceptance
invariants. It does not prove that the Python parser/exporter constructed that
table faithfully from original source text. The runtime resolver still rejects
zero or multiple candidates as a defensive check.


## Deliberate boundaries

The certificate's modules contain declaration expressions only. The root
module's final run expression remains outside this certificate format.
Accordingly, these checks establish consistency of spelling-to-ID resolution
inside the encoded declarations; they do not establish resolution of run.

The record is self-contained and does not embed the original source files.
The Lean consumer checks the internal consistency of the supplied spelling,
binder table, module namespace, and numeric IDs. It does not prove that the
parser or exporter copied those spellings faithfully from source text. Parser
correctness, source type checking, runtime evaluation, and source-to-core
denotational preservation remain separate proof obligations.

Canonical JSON byte encoding remains the v1 encoding: UTF-8 with ASCII escaping,
sorted object keys, and compact separators.
