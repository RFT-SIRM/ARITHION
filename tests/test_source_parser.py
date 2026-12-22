"""Parser v0.1 grammar, span, diagnostic, and resource-bound regression tests."""

from fractions import Fraction
import unittest

from arithion.core.types import BOOL, GAUSSIAN_RAT, RAT, FunctionType
from arithion.language import (
    BinaryExpr, BooleanExpr, CallExpr, FunctionDeclaration, LambdaExpr,
    LocalLetExpr, NameExpr, NumberExpr, ParseError, ValueDeclaration,
    parse_module,
)


class ModuleStructureTests(unittest.TestCase):
    def test_library_module_parses_without_run_expression(self):
        module = parse_module("module math.core; let value: Rat = 2;", "math/core.ar")
        self.assertEqual(module.name, "math.core")
        self.assertEqual(module.imports, ())
        self.assertEqual(len(module.declarations), 1)
        self.assertIsNone(module.run_expression)
        self.assertEqual(module.span.source, "math/core.ar")

    def test_imports_precede_value_and_function_declarations(self):
        source = (
            "module app.main;\n"
            "import math.rational;\n"
            "import logic.boolean;\n"
            "let half: Rat = 1/2;\n"
            "fn twice(x: Rat) -> Rat = x+x;\n"
            "run twice(half);\n"
        )
        module = parse_module(source)
        self.assertEqual(
            [item.module_name for item in module.imports],
            ["math.rational", "logic.boolean"],
        )
        self.assertIsInstance(module.declarations[0], ValueDeclaration)
        self.assertIsInstance(module.declarations[1], FunctionDeclaration)
        self.assertIsInstance(module.run_expression, CallExpr)

    def test_duplicate_declarations_share_one_namespace(self):
        source = "module m; let x: Rat=1; fn x(y: Rat)->Rat=y;"
        with self.assertRaises(ParseError) as raised:
            parse_module(source)
        diagnostic = raised.exception.diagnostic
        self.assertEqual(diagnostic.code, "E_DUPLICATE_DECLARATION")
        self.assertIsNotNone(diagnostic.previous_span)
        self.assertLess(diagnostic.previous_span.start, diagnostic.span.start)

    def test_import_after_declaration_is_rejected(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("module m; let x: Rat=1; import other.module;")
        self.assertEqual(raised.exception.diagnostic.code, "E_UNEXPECTED_TOKEN")

    def test_run_must_be_last_and_unique(self):
        for source in (
            "module m; run 1; let x: Rat=2;",
            "module m; run 1; run 2;",
        ):
            with self.subTest(source=source), self.assertRaises(ParseError) as raised:
                parse_module(source)
            self.assertEqual(raised.exception.diagnostic.code, "E_UNEXPECTED_TOKEN")

    def test_source_comments_are_ignored(self):
        module = parse_module(
            "# header\nmodule m; # no imports\nlet x: Rat=2; # trailing\nrun x;"
        )
        self.assertEqual(len(module.declarations), 1)
        self.assertIsInstance(module.run_expression, NameExpr)


class TypeAndExpressionTests(unittest.TestCase):
    def test_scalar_and_nested_function_types(self):
        module = parse_module(
            "module m; let a: Rat=1; let b: Bool=true; "
            "let c: GaussianRat=2; "
            "let f: Fn(Rat,Fn(Bool,GaussianRat))="
            "lambda x: Rat => lambda y: Bool => 1;"
        )
        self.assertEqual(module.declarations[0].declared_type, RAT)
        self.assertEqual(module.declarations[1].declared_type, BOOL)
        self.assertEqual(module.declarations[2].declared_type, GAUSSIAN_RAT)
        self.assertEqual(
            module.declarations[3].declared_type,
            FunctionType(RAT, FunctionType(BOOL, GAUSSIAN_RAT)),
        )

    def test_exact_rational_literals_are_reduced(self):
        module = parse_module(
            "module m; let x: Rat=6/8; let y: Rat=-3/9; run x+y;"
        )
        self.assertEqual(module.declarations[0].value.value, Fraction(3, 4))
        self.assertEqual(module.declarations[1].value.value, Fraction(-1, 3))

    def test_operator_precedence_and_left_associativity(self):
        module = parse_module("module m; run 1+2*3+4;")
        expression = module.run_expression
        self.assertIsInstance(expression, BinaryExpr)
        self.assertEqual(expression.operator, "+")
        self.assertIsInstance(expression.left, BinaryExpr)
        self.assertEqual(expression.left.operator, "+")
        self.assertIsInstance(expression.left.right, BinaryExpr)
        self.assertEqual(expression.left.right.operator, "*")

    def test_equality_has_lower_precedence_than_addition(self):
        module = parse_module("module m; run 1+2==3;")
        self.assertIsInstance(module.run_expression, BinaryExpr)
        self.assertEqual(module.run_expression.operator, "==")
        self.assertIsInstance(module.run_expression.left, BinaryExpr)
        self.assertEqual(module.run_expression.left.operator, "+")

    def test_function_application_binds_more_tightly_than_multiplication(self):
        module = parse_module("module m; run f(2)*3;")
        expression = module.run_expression
        self.assertIsInstance(expression, BinaryExpr)
        self.assertEqual(expression.operator, "*")
        self.assertIsInstance(expression.left, CallExpr)

    def test_lambda_local_let_and_boolean_nodes(self):
        module = parse_module(
            "module m; run lambda f: Fn(Rat,Rat) => let x: Rat=f(2) in true;"
        )
        self.assertIsInstance(module.run_expression, LambdaExpr)
        self.assertIsInstance(module.run_expression.body, LocalLetExpr)
        self.assertIsInstance(module.run_expression.body.body, BooleanExpr)

    def test_parentheses_are_included_in_expression_span(self):
        source = "module m; run (1+2);"
        module = parse_module(source, "span.ar")
        span = module.run_expression.span
        self.assertEqual(source[span.start:span.end], "(1+2)")
        self.assertEqual((span.line, span.column), (1, 15))

    def test_numeric_and_boolean_literals_have_expected_nodes(self):
        module = parse_module("module m; let x: Rat=5; run false;")
        self.assertIsInstance(module.declarations[0].value, NumberExpr)
        self.assertIsInstance(module.run_expression, BooleanExpr)
        self.assertFalse(module.run_expression.value)

    def test_negative_non_literal_expression_is_not_in_grammar(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("module m; run -(1+2);")
        self.assertEqual(raised.exception.diagnostic.code, "E_INVALID_UNARY_MINUS")

    def test_call_requires_exactly_one_argument(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("module m; run f();")
        self.assertEqual(raised.exception.diagnostic.code, "E_EXPECTED_EXPRESSION")
        with self.assertRaises(ParseError):
            parse_module("module m; run f(1,2);")


class DiagnosticAndBoundaryTests(unittest.TestCase):
    def test_unexpected_character_has_source_line_and_column(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("module m;\nrun @;\n", "bad.ar")
        span = raised.exception.diagnostic.span
        self.assertEqual(raised.exception.diagnostic.code, "E_UNEXPECTED_CHARACTER")
        self.assertEqual((span.source, span.line, span.column), ("bad.ar", 2, 5))
        self.assertEqual(span.end, span.start + 1)

    def test_unknown_type_has_stable_code(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("module m; let x: Unknown=1;")
        self.assertEqual(raised.exception.diagnostic.code, "E_UNKNOWN_TYPE")

    def test_zero_denominator_is_rejected(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("module m; run 1/0;")
        self.assertEqual(raised.exception.diagnostic.code, "E_INVALID_RATIONAL")

    def test_numeric_literal_digit_limit_is_enforced(self):
        literal = "9" * 4097
        with self.assertRaises(ParseError) as raised:
            parse_module(f"module m; run {literal};")
        self.assertEqual(raised.exception.diagnostic.code, "E_NUMERIC_LITERAL_LIMIT")

    def test_identifier_limit_and_ascii_policy_match_core(self):
        with self.assertRaises(ParseError) as too_long:
            parse_module("module m; let " + "a" * 129 + ": Rat=1;")
        self.assertEqual(too_long.exception.diagnostic.code, "E_INVALID_IDENTIFIER")
        with self.assertRaises(ParseError) as non_ascii:
            parse_module("module m; let café: Rat=1;")
        self.assertEqual(non_ascii.exception.diagnostic.code, "E_UNEXPECTED_CHARACTER")

    def test_reserved_words_cannot_be_declaration_names(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("module m; let run: Rat=1;")
        self.assertEqual(raised.exception.diagnostic.code, "E_EXPECTED_IDENTIFIER")

    def test_expression_nesting_limit_is_enforced(self):
        source = "module m; run " + "(" * 140 + "1" + ")" * 140 + ";"
        with self.assertRaises(ParseError) as raised:
            parse_module(source)
        self.assertEqual(raised.exception.diagnostic.code, "E_PARSE_DEPTH")

    def test_type_nesting_limit_is_enforced(self):
        nested = "Fn(Rat," * 140 + "Rat" + ")" * 140
        source = f"module m; let f: {nested}=1;"
        with self.assertRaises(ParseError) as raised:
            parse_module(source)
        self.assertEqual(raised.exception.diagnostic.code, "E_PARSE_DEPTH")

    def test_left_associative_expression_chain_obeys_ast_depth_limit(self):
        expression = "+".join("1" for _ in range(180))
        with self.assertRaises(ParseError) as raised:
            parse_module(f"module m; run {expression};")
        self.assertEqual(raised.exception.diagnostic.code, "E_PARSE_DEPTH")

    def test_token_budget_is_enforced(self):
        source = "module m; run " + "+".join("1" for _ in range(50_005)) + ";"
        with self.assertRaises(ParseError) as raised:
            parse_module(source)
        self.assertEqual(raised.exception.diagnostic.code, "E_TOKEN_LIMIT")

    def test_source_size_budget_is_enforced_before_lexing(self):
        source = " " * 1_000_001
        with self.assertRaises(ParseError) as raised:
            parse_module(source, "large.ar")
        self.assertEqual(raised.exception.diagnostic.code, "E_SOURCE_SIZE")
        self.assertEqual(raised.exception.diagnostic.span.source, "large.ar")

    def test_non_text_source_and_source_name_are_rejected(self):
        with self.assertRaises(TypeError):
            parse_module(b"module m;")
        with self.assertRaises(TypeError):
            parse_module("module m;", 12)

    def test_empty_source_requires_module_header(self):
        with self.assertRaises(ParseError) as raised:
            parse_module("")
        self.assertEqual(raised.exception.diagnostic.code, "E_EXPECTED_KEYWORD")


if __name__ == "__main__":
    unittest.main()
