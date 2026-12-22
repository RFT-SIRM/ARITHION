# Source expression and type parser v0.1

## Scope

The Lean module `Arithion.SourceParsing` parses the v0.1 expression and type
grammars from tokens produced by `Arithion.SourceLexing`. The parser is
pre-resolution: names remain source strings and source spans remain attached
to AST nodes. It does not assign global or binder IDs, build module namespaces,
or construct the certificate `SourceExpr` whose variables use numeric names.

The parsed expression constructors are:

- rational and Boolean literals;
- identifiers with their original spelling;
- binary addition, multiplication, and equality;
- single-argument function calls;
- lambda expressions with a parsed source type;
- non-recursive local `let` expressions with a parsed source type.

The type grammar is `Rat`, `GaussianRat`, `Bool`, and nested
`Fn(domain,codomain)`.

## Parsing behavior

The expression parser uses precedence climbing with precedence levels matching
the executable parser: equality (5), addition (10), multiplication (20), and
application (30). Binary operators are left-associative. Lambda and local-let
expressions bind as the lowest-precedence forms and parse their bodies as
complete expressions. Parentheses replace the outer AST node span to include
the delimiters, matching the immutable Python AST behavior.

Unary minus is accepted only immediately before a numeric literal. Rational
literals use exact reduced `Rat` values and reject zero denominators and more
than 4,096 decimal digits. Identifiers are ASCII lexer tokens, case-sensitive,
at most 128 characters, and cannot be reserved words when used as binders.

The parser has explicit fuel and recursive-descent depth limits. After parsing,
an iterative AST-depth pass separately rejects operator/application trees deeper
than 128, including long left-associative chains that do not require recursive
parser calls. This mirrors the two distinct guards in the Python implementation.

Errors expose the stable v0.1 diagnostic code and primary half-open source
span. The parser fixture compares these fields along with complete AST shape,
literal values, identifier spellings, types, and every expression-node span.

## Cross-implementation fixture

CI generates JSON fixtures by calling the production Python `_Lexer` and
`_Parser` methods directly, then running the same post-parse expression-depth
validation used by `parse_module`. The Lean fixture runner independently
parses each source string and compares its structural JSON projection with
the Python AST projection. It also compares diagnostic codes and source spans
for malformed inputs.

The fixture covers every bounded expression node and all source type forms,
including precedence/associativity, chained calls, nested lambda/local-let
expressions, parentheses, unary minus, rational reduction, malformed calls,
trailing tokens, unknown/malformed types, identifier and numeric limits, and
parser/type nesting limits.

This is finite regression evidence between the Python parser and the Lean
reference parser. It is not, by itself, a theorem that the Python parser
implements the grammar for arbitrary input.

## Trust boundary

This parser produces a string-named, span-carrying AST. The separate resolver
must still establish direct-import visibility, lexical shadowing, dependency
order, and canonical numeric IDs. This parser does not prove namespace
construction, source-to-core lowering, or runtime semantics. The existing
`SourceExpr` and resolver certificate proofs continue to operate on
already-resolved numeric identifiers.
