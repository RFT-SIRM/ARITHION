"""Generate Python/Lean source-expression and type parser conformance fixtures."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from arithion.core.types import BoolType, FunctionType, GaussianRatType, RatType
from arithion.language.parser import _Lexer, _Parser, _validate_expression_depth
from arithion.language.parser import parse_module
from arithion.language.syntax import (
    BinaryExpr,
    BooleanExpr,
    CallExpr,
    FunctionDeclaration,
    LambdaExpr,
    LocalLetExpr,
    NameExpr,
    NumberExpr,
    ParseError,
    ValueDeclaration,
)


def span_record(span) -> dict[str, object]:
    return {
        "source": span.source,
        "start": span.start,
        "end": span.end,
        "line": span.line,
        "column": span.column,
        "end_line": span.end_line,
        "end_column": span.end_column,
    }


def type_record(value) -> dict[str, object]:
    if isinstance(value, RatType):
        return {"tag": "rat"}
    if isinstance(value, GaussianRatType):
        return {"tag": "gaussianRat"}
    if isinstance(value, BoolType):
        return {"tag": "bool"}
    if isinstance(value, FunctionType):
        return {
            "tag": "function",
            "domain": type_record(value.domain),
            "codomain": type_record(value.codomain),
        }
    raise AssertionError(f"unhandled type node: {type(value).__name__}")


def expression_record(expression) -> dict[str, object]:
    span = span_record(expression.span)
    if isinstance(expression, NumberExpr):
        return {
            "tag": "number",
            "numerator": str(expression.value.numerator),
            "denominator": str(expression.value.denominator),
            "span": span,
        }
    if isinstance(expression, BooleanExpr):
        return {"tag": "boolean", "value": expression.value, "span": span}
    if isinstance(expression, NameExpr):
        return {"tag": "name", "name": expression.name, "span": span}
    if isinstance(expression, BinaryExpr):
        return {
            "tag": "binary",
            "operator": expression.operator,
            "left": expression_record(expression.left),
            "right": expression_record(expression.right),
            "span": span,
        }
    if isinstance(expression, CallExpr):
        return {
            "tag": "call",
            "function": expression_record(expression.function),
            "argument": expression_record(expression.argument),
            "span": span,
        }
    if isinstance(expression, LambdaExpr):
        return {
            "tag": "lambda",
            "parameter": expression.parameter,
            "parameter_type": type_record(expression.parameter_type),
            "body": expression_record(expression.body),
            "span": span,
        }
    if isinstance(expression, LocalLetExpr):
        return {
            "tag": "localLet",
            "name": expression.name,
            "declared_type": type_record(expression.declared_type),
            "value": expression_record(expression.value),
            "body": expression_record(expression.body),
            "span": span,
        }
    raise AssertionError(f"unhandled expression node: {type(expression).__name__}")


def parse_expression_case(name: str, source: str) -> dict[str, object]:
    source_name = f"{name}.expr"
    try:
        parser = _Parser(_Lexer(source, source_name).lex())
        expression = parser.parse_expression()
        if parser.current[0] != "EOF":
            parser.error(
                "E_UNEXPECTED_TOKEN",
                f"unexpected token {parser.current[1]!r}",
            )
        _validate_expression_depth(expression)
        return {
            "name": name,
            "source": source,
            "ast": expression_record(expression),
        }
    except ParseError as error:
        return {
            "name": name,
            "source": source,
            "error": {
                "code": error.diagnostic.code,
                "span": span_record(error.diagnostic.span),
            },
        }


def parse_type_case(name: str, source: str) -> dict[str, object]:
    source_name = f"{name}.type"
    try:
        parser = _Parser(_Lexer(source, source_name).lex())
        source_type = parser.parse_type()
        if parser.current[0] != "EOF":
            parser.error(
                "E_UNEXPECTED_TOKEN",
                f"unexpected token {parser.current[1]!r}",
            )
        return {
            "name": name,
            "source": source,
            "type": type_record(source_type),
        }
    except ParseError as error:
        return {
            "name": name,
            "source": source,
            "error": {
                "code": error.diagnostic.code,
                "span": span_record(error.diagnostic.span),
            },
        }



def declaration_module_record(declaration) -> dict[str, object]:
    span = span_record(declaration.span)
    if isinstance(declaration, ValueDeclaration):
        return {
            "tag": "value",
            "name": declaration.name,
            "declared_type": type_record(declaration.declared_type),
            "value": expression_record(declaration.value),
            "span": span,
        }
    if isinstance(declaration, FunctionDeclaration):
        return {
            "tag": "function",
            "name": declaration.name,
            "parameter": declaration.parameter,
            "parameter_type": type_record(declaration.parameter_type),
            "result_type": type_record(declaration.result_type),
            "body": expression_record(declaration.body),
            "span": span,
        }
    raise AssertionError(f"unhandled declaration node: {type(declaration).__name__}")


def module_record(module) -> dict[str, object]:
    return {
        "name": module.name,
        "imports": [
            {"module_name": item.module_name, "span": span_record(item.span)}
            for item in module.imports
        ],
        "declarations": [
            declaration_module_record(item) for item in module.declarations
        ],
        "run_expression": (
            None if module.run_expression is None
            else expression_record(module.run_expression)
        ),
        "span": span_record(module.span),
    }


def parse_module_case(name: str, source: str) -> dict[str, object]:
    source_name = f"{name}.ar"
    try:
        module = parse_module(source, source_name)
        return {"name": name, "source": source, "module": module_record(module)}
    except ParseError as error:
        diagnostic = error.diagnostic
        return {
            "name": name,
            "source": source,
            "error": {
                "code": diagnostic.code,
                "span": span_record(diagnostic.span),
                "previous_span": (
                    None if diagnostic.previous_span is None
                    else span_record(diagnostic.previous_span)
                ),
            },
        }


def make_modules() -> list[dict[str, object]]:
    cases = [
        (
            "library_module",
            "module math.core; let value: Rat = 2;",
        ),
        (
            "imports_declarations_and_run",
            "module app.main;\n"
            "import math.rational;\n"
            "import logic.boolean;\n"
            "let half: Rat = 1/2;\n"
            "fn twice(x: Rat) -> Rat = x+x;\n"
            "run twice(half);\n",
        ),
        (
            "comments_and_empty_library",
            "# header\nmodule math.empty; # no imports or declarations\n",
        ),
        (
            "nested_function_types",
            "module types.nested; "
            "let transform: Fn(Rat,Fn(Bool,GaussianRat))="
            "lambda x: Rat => lambda flag: Bool => 2;",
        ),
        (
            "local_let_and_lambda_run",
            "module app.run; run lambda f: Fn(Rat,Rat) => "
            "let x: Rat=f(2) in x+1;",
        ),
        (
            "duplicate_declarations",
            "module m; let x: Rat=1; fn x(y: Rat)->Rat=y;",
        ),
        (
            "import_after_declaration",
            "module m; let x: Rat=1; import other.module;",
        ),
        (
            "run_not_last",
            "module m; run 1; let x: Rat=2;",
        ),
        (
            "duplicate_run",
            "module m; run 1; run 2;",
        ),
        (
            "declaration_after_run",
            "module m; run 1; fn later(x: Rat)->Rat=x;",
        ),
        (
            "reserved_module_name",
            "module run;",
        ),
        (
            "malformed_module_path",
            "module m.;",
        ),
        (
            "missing_module_semicolon",
            "module m let x: Rat=1;",
        ),
        (
            "reserved_declaration_name",
            "module m; let run: Rat=1;",
        ),
        (
            "unknown_declaration_type",
            "module m; let x: Unknown=1;",
        ),
        (
            "function_missing_parameter_type",
            "module m; fn f(x:)->Rat=x;",
        ),
        (
            "missing_declaration_semicolon",
            "module m; let x: Rat=1",
        ),
        (
            "missing_run_semicolon",
            "module m; run 1",
        ),
        (
            "invalid_unary_minus_in_run",
            "module m; run -(1+2);",
        ),
        (
            "zero_denominator_in_declaration",
            "module m; let x: Rat=1/0;",
        ),
        (
            "unexpected_character",
            "module m;\nrun @;\n",
        ),
        (
            "oversized_identifier",
            "module m; let " + "a" * 129 + ": Rat=1;",
        ),
        (
            "numeric_literal_limit",
            "module m; run " + "9" * 4097 + ";",
        ),
        (
            "nested_type_depth",
            "module m; let f: " + "Fn(Rat," * 130 + "Rat" + ")" * 130 + "=1;",
        ),
        (
            "left_associative_ast_depth",
            "module m; run " + "+".join("1" for _ in range(180)) + ";",
        ),
        (
            "empty_source",
            "",
        ),
    ]
    return [parse_module_case(name, source) for name, source in cases]


def make_expressions() -> list[dict[str, object]]:
    cases = [
        ("rational", "123/456"),
        ("negative_rational", "-0006/0008"),
        ("boolean", "false"),
        ("name", "source_value"),
        ("precedence_and_associativity", "1+2*3+4==5==6"),
        ("nested_calls", "f(1)(g(2))"),
        ("lambda", "lambda x: Rat => x+1/2"),
        ("local_let", "let x: Rat=1/2 in x+2"),
        (
            "nested_function_type_and_shadowing",
            "lambda x: Fn(Rat,Fn(Bool,GaussianRat)) => "
            "(lambda x: Rat => x)(1)",
        ),
        ("parenthesized_span", "(1+2)*3"),
        ("boolean_equality", "true==false==true"),
        ("call_argument_lambda", "apply(lambda x: Rat => x+1)(2)"),
        ("call_argument_local_let", "apply(let x: Rat=1 in x+2)(3)"),
        ("invalid_unary_minus", "-(1+2)"),
        ("empty_call", "f()"),
        ("multiple_call_arguments", "f(1,2)"),
        ("trailing_token", "1 2"),
        ("reserved_word_expression", "run"),
        ("zero_denominator", "1/0"),
        ("numeric_digit_limit", "9" * 4097),
        ("identifier_length_limit", "a" * 129),
        ("nested_expression_depth", "(" * 130 + "1" + ")" * 130),
        ("left_associative_ast_depth", "+".join("1" for _ in range(180))),
    ]
    return [parse_expression_case(name, source) for name, source in cases]


def make_types() -> list[dict[str, object]]:
    cases = [
        ("rat", "Rat"),
        ("gaussian_rat", "GaussianRat"),
        ("bool", "Bool"),
        ("nested_function", "Fn(Rat,Fn(Bool,GaussianRat))"),
        ("function_domain_codomain", "Fn(Fn(Rat,Bool),Fn(GaussianRat,Rat))"),
        ("unknown_type", "Unknown"),
        ("missing_function_comma", "Fn(Rat)"),
        ("trailing_type", "Rat Bool"),
        ("nested_type_depth", "Fn(Rat," * 130 + "Rat" + ")" * 130),
    ]
    return [parse_type_case(name, source) for name, source in cases]


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: generate_source_parser_fixture.py OUTPUT_PATH")
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(
        {
            "version": 1,
            "expressions": make_expressions(),
            "types": make_types(),
            "modules": make_modules(),
        },
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    output.write_text(raw, encoding="utf-8")
    if output.read_text(encoding="utf-8") != raw:
        raise RuntimeError("source parser fixture was not written exactly")


if __name__ == "__main__":
    main()
