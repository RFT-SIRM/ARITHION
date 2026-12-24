# Resolver-order certificate v1

## Purpose and verification boundary

`export_resolver_order_certificate(sources, root_module)` returns a JSON-compatible
object for the reachable module graph. It records deterministic global and
lexical-binder identifiers, direct imported names, local declaration
dependencies, and the declaration order selected by the compiler.

This export records name resolution and declaration ordering. It is not a
type-checking or execution certificate. The Python compiler continues to
perform elaboration and core type checking independently.

The bounded Lean decoder in
`formalization/Arithion/ResolverCertificateJson.lean` parses this canonical JSON
and reconstructs the typed Lean values consumed by the existing order checker.
CI runs a fixed one-module fixture and generates a three-module
`base.math → bridge.math → app.main` fixture with the Python exporter, then
passes both documents through that decoder and checker. The generated fixture
covers direct imports, non-transitive visibility, local declaration edges,
top-level functions, nested lambdas, and local lets. This validates the
interchange format and decoded order certificates; it does not prove the
Python parser or resolver implementation correct.

## Top-level document

The result has these fields:

- `version`: integer `1`.
- `name_encoding`: `sorted-global-declarations-then-lexical-binder-paths-v1`.
- `root_module`: the requested dotted module path.
- `module_order`: reachable modules in deterministic dependency-first order.
  Each module's imports are visited by ascending module path; a module is
  emitted after all of its reachable imports.
- `name_table`: global and lexical-binder identifier records.
- `modules`: one certificate record per reachable module, in
  `module_order`.

Unreachable source-map entries are not parsed into the reachable graph.
Reachable modules use the same source-size, module-count, declaration-count,
import-cycle, duplicate-import, namespace, and declaration-cycle rules as the
compiler.

## Identifier table

Global IDs are assigned by sorting the source-level
`(module path, declaration name)` pairs lexicographically, starting at zero.
This ordering is independent of compiler-private generated binding names.

Global name-table entries contain `id`, `kind="global"`, `module`, and
`declaration`. They are emitted in the same canonical order. No hash or
compiler-private symbol is part of the certificate identity scheme.

Lexical binders include function parameters, lambda parameters, and
non-recursive local-let binders. Their structural key is
`(module path, declaration name, lexical path)`. Binder keys are sorted
lexicographically and assigned IDs immediately after the global ID range.
Binder entries contain `id`, `kind="binder"`, `module`,
`declaration`, and `path`.

Paths use structural components such as `function_parameter`,
`function_body`, `lambda_parameter`, `lambda_body`, `let_name`,
`let_value`, `let_body`, `left`, `right`, `function`, and
`argument`. They do not depend on source spans or declaration input order.
All identifiers in the combined table are dense, unique integers from zero
through the table length minus one.

The Lean decoder verifies global IDs directly against the source-level
`(module path, declaration name)` ordering and verifies binder IDs against
their structural keys. Compiler-private generated symbols are deliberately
excluded from the certificate and from the checker trust boundary.

## Per-module record

Each module record contains:

- `module`: the module path.
- `imports`: direct imported module paths, sorted lexicographically and unique.
- `external_names`: IDs exported by directly imported modules only, ordered
  by imported module path and then declaration name. The `imports` list is
  the exact direct-import set used to derive these IDs; transitive imports are
  not re-exported.
- `declarations`: local declaration records in ascending declaration-name order.
  Each record contains numeric `name` ID, textual `declaration` name,
  `kind` (`value` or `function`), `type`, and `value`.
- `certificate`: `declared_nodes`, `dependency_edges`, and
  `ordered_declarations`, which repeat the same records in dependency order.

`declared_nodes` contains the global IDs of `declarations` in the same
order. Each dependency edge is `[dependency_id, dependent_id]`, oriented
from prerequisite to declaration that uses it. Only same-module declaration
dependencies are included. Edges are emitted by ascending dependent name and
then ascending dependency name.

`ordered_declarations` contains the same local declaration records in the
order returned by the compiler's Kahn topological sort. Among simultaneously
ready declarations, ascending declaration names determine the next item.
Cycles are rejected by the resolver; no certificate is returned for a cyclic
module.

## Type and expression records

Types use tagged objects:

- `{"tag":"rat"}`
- `{"tag":"gaussianRat"}`
- `{"tag":"bool"}`
- `{"tag":"function","domain":TYPE,"codomain":TYPE}`

Expression records mirror the source-expression fragment:

- rational:
  `{"tag":"rational","numerator":STRING,"denominator":STRING}`
- boolean: `{"tag":"boolean","value":BOOL}`
- variable: `{"tag":"variable","name":ID}`
- addition, multiplication, equality:
  `{"tag":TAG,"left":EXPR,"right":EXPR}`
- application:
  `{"tag":"apply","function":EXPR,"argument":EXPR}`
- lambda:
  `{"tag":"lambda","parameter":ID,"domain":TYPE,"body":EXPR}`
- non-recursive let:
  `{"tag":"letIn","name":ID,"type":TYPE,"value":EXPR,"body":EXPR}`

Rational numerator and denominator strings come from reduced exact
`fractions.Fraction` values; denominators are positive. A top-level function
declaration has `kind="function"` and is encoded as a lambda expression,
with its complete function type in the declaration's `type` field. A value
declaration has `kind="value"` and may itself contain a lambda expression.

The module's `run` expression is not included in the declaration certificate.
The exporter checks its free names against the root namespace; the compiler
still performs its type checking and lowering.

## Canonical JSON bytes

The exporter returns a structured object, not bytes. For a stable UTF-8
transport representation, encode it as:

```python
json.dumps(
    certificate,
    ensure_ascii=True,
    sort_keys=True,
    separators=(",", ":"),
).encode("utf-8")
```

## Consumer checks

A consumer must reject:

- unknown certificate versions or name encodings;
- duplicate or missing identifiers and declarations;
- module imports that do not precede their importer in `module_order`;
- external IDs that do not exactly equal declarations exported by direct imports;
- a declared-node list that differs from the declaration records;
- missing, extra, or reversed dependency edges;
- an ordered declaration list that is not an exact permutation;
- declarations whose local dependencies are not available earlier;
- imported identifiers absent from the direct-import external-name list;
- malformed type or expression tags;
- non-canonical rational numerator/denominator strings.

The Lean checker verifies declaration order after the document has
been decoded to `SourceDeclaration` and `ResolverOrderCertificate`. The
decoder enforces the encoded structure and invokes the order checker; neither
component proves that the Python parser, resolver, or internal symbol
generator produced a particular certificate.
