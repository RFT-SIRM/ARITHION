# Arithion source language v0.1

**Status:** bounded parser, explicit module resolver, and typed lowering implemented. Formal source-to-IR preservation remains open.

## Lexical rules

- Source text is a sequence of Unicode scalar values; lone UTF-16 surrogate code points in Python strings are rejected as unexpected characters. Identifiers are ASCII and case-sensitive.
- An identifier matches `[A-Za-z_][A-Za-z0-9_]{0,127}`.
- Reserved words: `module`, `import`, `let`, `fn`, `run`, `lambda`, `in`, `true`, and `false`.
- Whitespace is exactly the Python 3.13 `str.isspace()` set: U+0009–U+000D, U+001C–U+0020, U+0085, U+00A0, U+1680, U+2000–U+200A, U+2028–U+2029, U+202F, U+205F, and U+3000. This explicit set is part of v0.1; it is not delegated to an unspecified host Unicode database.
- `#` starts a line comment. A comment ends only at LF (U+000A) or end of input; CR and the Unicode line/paragraph separators do not terminate it.
- Source offsets and columns count Unicode code points, not UTF-8 bytes or display cells. Lines are one-based and advance only at LF; tabs and all non-LF characters advance the column by one.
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

## Module resolution and elaboration

Compilation accepts an explicit mapping from dotted module paths to source strings and a root module name. It performs no filesystem lookup and compiles only modules reachable from the root. Imports expose declarations from the directly imported module only; transitive re-export is not supported.

The resolver rejects missing modules, module-header/mapping-key mismatches, duplicate imports, import cycles, imported-module `run` expressions, ambiguous directly imported names, and local declarations that shadow imported names. Top-level values and functions share one namespace. Forward references are allowed when declaration dependencies are acyclic; recursive declaration dependencies are rejected.

Declaration dependencies are resolved deterministically. Internal identifiers are generated deterministically from module and declaration identity and checked against all source identifiers. Expressions lower only to existing core nodes. Each declaration is inferred and checked against its annotation; the root expression is checked; the final nested-let program is inferred again before evaluation.

The executable API is `compile_sources(sources, root_module)` followed by `evaluate_program(compiled_program)`. No new core term constructors or proof rules are introduced.

## Resolver resource limits

| Input | Limit |
|---|---:|
| Source characters per module | 1,000,000 |
| Reachable modules | 128 |
| Source-map entries | 4,096 |
| Total reachable source characters | 8,000,000 |
| Top-level declarations across reachable modules | 256 |
| Expression AST depth | 128 |

The expression AST is checked iteratively, including long left-associative operator chains which do not increase recursive parser call depth.

## Evidence boundary

The parser, resolver, and lowering implementation are Python code covered by regression tests. The closed Q-equality Lean formalization does not prove parsing, name resolution, elaboration, or source-to-IR preservation. Source programs are not `KERNEL-CHECKED` merely because they compile. A separate formal preservation theorem is required.

