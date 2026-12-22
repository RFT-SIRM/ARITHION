# Source parser v0.1

## Scope

The Lean module `Arithion.SourceParsing` parses complete v0.1 source modules,
expressions, and types from tokens produced by `Arithion.SourceLexing`.
Parsing is pre-resolution: module paths, imported module names, declaration
names, and local names remain source strings; source spans remain attached to
the corresponding AST nodes. The parser does not assign global or binder IDs,
build module namespaces, or construct the certificate `SourceExpr` whose
variables use numeric names.

A parsed module retains its dotted module name, ordered imports, ordered value
and function declarations, optional root `run` expression, and complete
module span. Value declarations retain their declared type, initializer, name,
and span. Function declarations retain the function name, parameter spelling,
parameter and result types, body, and span. Expressions retain rational and
Boolean literals, source identifiers, binary operations, one-argument calls,
lambdas, and non-recursive local `let` expressions.

The type grammar is `Rat`, `GaussianRat`, `Bool`, and nested
`Fn(domain,codomain)`.

## Module grammar and constraints

A module consists of a `module` header followed by zero or more imports,
zero or more declarations, an optional `run` expression, and EOF. Imports
must precede declarations. A declaration is either:

- `let name : Type = expression;`
- `fn name(parameter : Type) -> Type = expression;`

The root `run` expression, when present, must be the final construct and
must be followed by a semicolon. Imports and declarations preserve source
order. Value and function declarations share one module namespace; a repeated
declaration spelling is rejected with `E_DUPLICATE_DECLARATION`, carrying
both the second declaration's primary span and the first declaration's
`previous_span`.

Module paths are dot-separated non-keyword identifiers. Identifiers are ASCII,
case-sensitive, at most 128 characters, and reserved words cannot be used for
module components, declaration names, parameters, or local binders.

## Expression and type parsing

The expression parser uses precedence climbing with precedence levels matching
the executable parser: equality (5), addition (10), multiplication (20), and
application (30). Binary operators are left-associative. Lambda and local-let
expressions bind as the lowest-precedence forms and parse their bodies as
complete expressions. Parentheses replace the outer AST node span to include
the delimiters, matching the immutable Python AST behavior.

Unary minus is accepted only immediately before a numeric literal. Rational
literals use exact reduced `Rat` values and reject zero denominators and more
than 4,096 decimal digits. The parser separately checks recursive-descent depth
and final AST depth (both bounded at 128), so long left-associative chains are
rejected even when their parser recursion is shallow.

The lexer/parser resource bounds include a 1,000,000-code-point source limit
and a 100,000-token limit. Errors expose the stable v0.1 diagnostic code and
primary half-open source span. Duplicate declarations also retain the first
declaration's span as `previous_span`.

## Cross-implementation fixtures

CI generates fixtures by calling the production Python `parse_module`,
`_Parser`, and `_Lexer` implementations directly. The Lean fixture runner
independently parses the same source strings and compares complete module,
expression, and type AST projections, exact rational values, identifier
spellings, import/declaration order, optional root expression, and all
corresponding spans. Malformed cases compare diagnostic codes and primary
spans, including the previous span for duplicate declarations.

The checked corpus covers module headers and dotted names, ordered imports,
value/function declarations, optional and final `run` expressions, comments,
duplicate declarations, reserved names, malformed module paths, malformed
declarations, expression/type errors, and parser resource boundaries. The
expression/type corpus also covers all AST constructors, precedence and
associativity, chained calls, nested lambda/local-let expressions, parentheses,
unary minus, rational reduction, malformed calls, trailing tokens, unknown
types, identifier and numeric limits, and parser/type nesting limits.

This is finite regression evidence between the Python implementation and the
Lean reference parser. It is not a theorem that the Python parser implements
the grammar for arbitrary input.

## Trust boundary

The parser produces a string-named, span-carrying AST. The separate resolver
must still establish direct-import visibility, lexical shadowing, dependency
order, and canonical numeric IDs. This parser does not prove namespace
construction, source-to-core lowering, or runtime semantics. The existing
`SourceExpr` and resolver certificate proofs continue to operate on
already-resolved numeric identifiers.
