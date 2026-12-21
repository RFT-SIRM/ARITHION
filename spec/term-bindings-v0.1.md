# Typed lexical bindings v0.1

**Status:** Implemented core-IR contract, not a surface-language grammar.

A core identifier is a case-sensitive ASCII string matching `[A-Za-z_][A-Za-z0-9_]{0,127}`. No Unicode normalization or case folding occurs.

A typing context maps identifiers to existing Arithion `Type` values. `infer(term, context)` resolves `Var(name)`; missing names and malformed contexts are rejected. Local bindings extend copied contexts, not caller-owned mappings.

A runtime environment maps identifiers to frozen `Binding(type, value)` records. Every supplied value is checked using the same constant-inhabitation predicate used for ordinary constants, and the type projection is checked before evaluation. Untyped environment entries are rejected.

`Let(name, value, body)` is non-recursive: its value is checked/evaluated in the outer context; its binding is available only in the body; shadowing is local and outer environments are not mutated.

Function types, lambda abstraction, closures, application, recursive declarations, modules, source syntax, imports, and source spans are outside this milestone.

Binding-free terms preserve serialization v1. Closed terms with `Var` or `Let` use term-only v2. Type/value documents remain v1. Free variables are not serializable without a context.
