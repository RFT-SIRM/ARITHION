# Arithion source language v0.1

**Status:** grammar and bounded parser implemented; module resolution and elaboration are separate, unfinished phases.

## Lexical rules

- Source text is Unicode, but identifiers are ASCII and case-sensitive.
- An identifier matches `[A-Za-z_][A-Za-z0-9_]{0,127}`.
- Reserved words: `module`, `import`, `let`, `fn`, `run`, `lambda`, `in`, `true`, and `false`.
- Whitespace separates tokens. `#` starts a line comment.
- Numeric literals are integers or contiguous rational literals `numerator/denominator`; decimal and exponent notation are excluded.
- A rational denominator must be nonzero; values are exact reduced fractions.
- Multi-character symbols: `->`, `=>`, `==`. Single-character symbols: `; . , : ( ) = + * -`.

## Module grammar

Imports precede declarations. A run expression, when present, is last.

```text
module        := "module" module_path ";" import* declaration* run?
import        := "import" module_path ";"
declaration   := value_decl | function_decl
value_decl    := "let" identifier ":" type "=" expression ";"
function_decl := "fn" identifier "(" identifier ":" type ")" "->" type "=" expression ";"
run           := "run" expression ";"
module_path   := identifier ("." identifier)*
```

A library module may omit `run`. A parsed root module may contain one `run`; the later compiler will require it for an executable program. The parser does not load files or resolve names. Top-level values and functions share one namespace; duplicate declaration names are rejected with both spans.

## Types

```text
type := "Rat" | "GaussianRat" | "Bool" | "Fn" "(" type "," type ")"
```

Function types are structural and may nest. Type aliases, polymorphism, dependent types, and implicit type inference in declaration headers are excluded from v0.1.

## Expressions

```text
expression     := lambda | local_let | equality
lambda         := "lambda" identifier ":" type "=>" expression
local_let      := "let" identifier ":" type "=" expression "in" expression
equality       := additive ("==" additive)*
additive       := multiplicative ("+" multiplicative)*
multiplicative := application ("*" application)*
application    := atom ("(" expression ")")*
atom           := rational_literal | "true" | "false" | identifier | "(" expression ")" | "-" rational_literal
```

Operators are left-associative. Precedence from low to high is equality, addition, multiplication, then function application. Unary minus applies only to a rational literal. Calls take exactly one argument. Division operators, conditionals, pattern matching, assignment, loops, and recursive binding are excluded.

## Source locations and diagnostics

Every AST expression, import, declaration, and module carries a source span. Offsets are zero-based, end-exclusive Unicode code-point offsets; line and column positions are one-based. Parse failures are `ParseError` values containing a stable diagnostic code, message, primary span, and optional previous span.

The AST is immutable and separate from the typed core IR. Parsed expressions remain source AST nodes until a later name-resolution and elaboration phase.

## Resource limits

| Input | Limit |
|---|---:|
| Source characters | 1,000,000 |
| Tokens, including EOF | 100,000 |
| Decimal digits per rational literal | 4,096 |
| Nested expression/type parser depth | 128 |
| Identifier length | 128 ASCII characters |

The parser rejects inputs beyond these bounds with structured diagnostics. Decimal integer conversion is chunked and does not depend on the process-wide Python integer-string conversion limit.

## Deliberately deferred semantics

The parser preserves import paths but does not resolve them. The next phase must define an explicit source mapping, direct-import visibility, deterministic dependency ordering, ambiguity and cycle errors, and duplicate import handling. Re-exports and filesystem search-path behavior are excluded initially.

The elaboration phase must lower only into existing typed IR constructors, resolve every free name, verify annotations, and call the existing `infer` before evaluation. The parser proves no source-to-IR preservation theorem. No source program is `KERNEL-CHECKED` merely because it parses.
