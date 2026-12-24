# Source-program certificate v1

## Purpose and compatibility

Source-program certificate v1 extends the proof-carrying resolver model to the
complete executable source-program expression. It is a separate envelope
around an unchanged resolver-order certificate v2. The v2 format, exporter,
and resolver-only decoder APIs remain unchanged.

The v1 envelope is canonical compact ASCII JSON and has exactly these keys:

```json
{
  "version": 1,
  "program_encoding": "source-program-v1-with-root-run",
  "resolver_certificate": { "...": "resolver-order certificate v2" },
  "root_run": { "...": "source expression record" },
  "root_run_type": { "...": "source type record" },
  "run_binders": []
}
```

The embedded resolver certificate is governed by
[resolver-order certificate v2](resolver-order-certificate-v2.md). The
`root_run` and `root_run_type` use the same expression/type record grammar as
v2 declaration records. Unknown or missing envelope fields, unsupported
versions, noncanonical JSON, and malformed nested records are rejected.

## Run-local binder identifiers

The embedded v2 name table remains intact. Run-local binders are represented
in `run_binders`, with the same binder-entry shape used by v2. Their owner is
the embedded root module and the synthetic declaration key is `$run`.

Run-local binder IDs form the contiguous suffix immediately following the
embedded v2 name table. The entries are ordered by the structural binder path.
The Lean decoder independently traverses the decoded `SourceExpr` and checks
exact equality of the sorted path/ID keys with the supplied run-binder table.
The accepted records must have valid source spellings and nonempty paths.

Path segments are shared with v2:

- Lambda parameter: `lambda_parameter`; body: `lambda_body`.
- Local-let binder: `let_name`; initializer: `let_value`; body: `let_body`.
- Binary operands: `left`, `right`.
- Application operands: `function`, `argument`.

Variable occurrences in the root run are checked by the same nearest-lexical-
binder / unique-visible-global resolver used by v2. The root-run namespace
contains declarations of the root module and declarations from its direct
imports only. Transitive imports are not re-exported. The decoder independently
projects variable occurrence paths and IDs from the decoded root expression
and requires exact ordered equality with the proof-carrying resolution records.

## Root-run typing

The root type context contains the root module's validated direct-import IDs,
then its declarations in certified dependency order. The decoder reuses the
typed v2 declaration evidence and runs syntax-directed Lean type inference on
the root expression in this context. Acceptance requires the inferred type to
equal `root_run_type`.

A successful decode returns the decoded typed declarations, decoded root
expression, its result type, run-local binder evidence, variable-resolution
evidence, and a `SourceHasType` derivation for the root expression.

The decoder also flattens every reachable module's certified ordered
declarations in canonical module order and checks the full sequence from an
empty source context. It checks the root expression in that completed global
context as well as in the root module's restricted direct-import/local context.
The returned evidence therefore includes a `SourceDeclarationsTyped`
derivation for all reachable declarations and a `CoreHasType` derivation for
the nested-let lowering of the complete flattened program plus the root run.
The lowering theorem constructs the corresponding empty core context by
structural type translation; no separate context-agreement assumption is
passed by the caller.

This is model-level source-to-core *typing* preservation for the decoded
program. It does not establish semantic equivalence with the Python compiler's
runtime term or evaluator.

## Evidence and trust boundary

This certificate establishes consistency and typing of the supplied decoded
Lean source-program model. It does not include the original source text and
does not prove that the Python parser implements the grammar for every input,
that the Python namespace builder always constructs the supplied model, or
that Python source-to-core lowering/evaluation is semantically equivalent to
the Lean model. Those remain separate proof obligations. The existing Lean
source/core typing-preservation theorem concerns its explicit source syntax,
context, and dependency-order premises; this certificate does not manufacture
those premises from arbitrary Python source text.

The Python exporter calls the executable compiler first, so a program without
a well-typed root `run` expression cannot be exported. The v2 resolver format
and APIs remain available to clients that need declaration-only resolver
validation.
