"""Bounded parser for the initial Arithion module and expression grammar."""
from __future__ import annotations
import re
from bisect import bisect_right
from dataclasses import replace
from fractions import Fraction

from arithion.core.names import validate_identifier
from arithion.core.types import BOOL, GAUSSIAN_RAT, RAT, FunctionType
from arithion.language.syntax import (
    BinaryExpr, BooleanExpr, CallExpr, Diagnostic, FunctionDeclaration,
    ImportDeclaration, LambdaExpr, LocalLetExpr, ModuleAst, NameExpr,
    NumberExpr, ParseError, SourceSpan, ValueDeclaration,
)

_MAX_SOURCE_CHARS = 1_000_000
_MAX_TOKENS = 100_000
_MAX_NUMERIC_DIGITS = 4_096
_MAX_PARSE_DEPTH = 128
_KEYWORDS = frozenset({
    "module", "import", "let", "fn", "run", "lambda", "in", "true", "false"
})

# Fixed v0.1 whitespace set, matching Python 3.13 str.isspace().
_SOURCE_WHITESPACE_CODEPOINTS = frozenset({
    9, 10, 11, 12, 13, 28, 29, 30, 31, 32, 133, 160, 5760,
    8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201,
    8202, 8232, 8233, 8239, 8287, 12288,
})
_MULTI_SYMBOLS = ("->", "=>", "==")
_SINGLE_SYMBOLS = frozenset(";.,:()=+*-")
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*", re.ASCII)
_INTEGER = re.compile(r"[0-9]+", re.ASCII)
_PRECEDENCE = {"==": 5, "+": 10, "*": 20}


class _Lexer:
    def __init__(self, source: str, source_name: str):
        self.source = source
        self.source_name = source_name
        self.line_starts = [0]
        for index, char in enumerate(source):
            if char == "\n":
                self.line_starts.append(index + 1)

    def span(self, start: int, end: int) -> SourceSpan:
        start_line_index = bisect_right(self.line_starts, start) - 1
        end_line_index = bisect_right(self.line_starts, end) - 1
        return SourceSpan(
            self.source_name, start, end,
            start_line_index + 1, start - self.line_starts[start_line_index] + 1,
            end_line_index + 1, end - self.line_starts[end_line_index] + 1,
        )

    def _append(self, tokens, kind: str, value: str, start: int, end: int):
        if len(tokens) >= _MAX_TOKENS:
            raise ParseError(Diagnostic(
                "E_TOKEN_LIMIT", f"token count exceeds {_MAX_TOKENS}",
                self.span(start, end),
            ))
        tokens.append((kind, value, self.span(start, end)))

    def lex(self):
        tokens = []
        position = 0
        text = self.source
        length = len(text)
        while position < length:
            char = text[position]
            if ord(char) in _SOURCE_WHITESPACE_CODEPOINTS:
                position += 1
                continue
            if char == "#":
                newline = text.find("\n", position)
                position = length if newline < 0 else newline + 1
                continue

            start = position
            multi = next(
                (symbol for symbol in _MULTI_SYMBOLS if text.startswith(symbol, position)),
                None,
            )
            if multi is not None:
                position += len(multi)
                self._append(tokens, "SYMBOL", multi, start, position)
                continue

            if char.isascii() and char.isdigit():
                integer = _INTEGER.match(text, position)
                position = integer.end()
                if (
                    position + 1 < length
                    and text[position] == "/"
                    and text[position + 1].isascii()
                    and text[position + 1].isdigit()
                ):
                    denominator = _INTEGER.match(text, position + 1)
                    position = denominator.end()
                self._append(tokens, "NUMBER", text[start:position], start, position)
                continue

            if char.isascii() and (char.isalpha() or char == "_"):
                identifier = _IDENTIFIER.match(text, position)
                position = identifier.end()
                self._append(tokens, "IDENT", identifier.group(), start, position)
                continue

            if char in _SINGLE_SYMBOLS:
                position += 1
                self._append(tokens, "SYMBOL", char, start, position)
                continue

            raise ParseError(Diagnostic(
                "E_UNEXPECTED_CHARACTER", f"unexpected character {char!r}",
                self.span(start, start + 1),
            ))

        self._append(tokens, "EOF", "", length, length)
        return tokens


class _Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.index = 0
        self.expression_depth = 0
        self.type_depth = 0

    @property
    def current(self):
        return self.tokens[self.index]

    def advance(self):
        token = self.current
        if token[0] != "EOF":
            self.index += 1
        return token

    def error(self, code: str, message: str, token=None):
        token = self.current if token is None else token
        raise ParseError(Diagnostic(code, message, token[2]))

    def match_symbol(self, value: str):
        if self.current[0] == "SYMBOL" and self.current[1] == value:
            return self.advance()
        return None

    def expect_symbol(self, value: str):
        token = self.match_symbol(value)
        if token is None:
            self.error("E_EXPECTED_SYMBOL", f"expected {value!r}")
        return token

    def match_keyword(self, value: str):
        if self.current[0] == "IDENT" and self.current[1] == value:
            return self.advance()
        return None

    def expect_keyword(self, value: str):
        token = self.match_keyword(value)
        if token is None:
            self.error("E_EXPECTED_KEYWORD", f"expected keyword {value!r}")
        return token

    def identifier(self):
        token = self.current
        if token[0] != "IDENT" or token[1] in _KEYWORDS:
            self.error("E_EXPECTED_IDENTIFIER", "expected a non-keyword identifier", token)
        self.advance()
        try:
            validate_identifier(token[1])
        except ValueError as exc:
            self.error("E_INVALID_IDENTIFIER", str(exc), token)
        return token[1], token[2]

    @staticmethod
    def cover(first: SourceSpan, last: SourceSpan) -> SourceSpan:
        return SourceSpan(
            first.source, first.start, last.end,
            first.line, first.column, last.end_line, last.end_column,
        )

    def module_path(self):
        first_name, first_span = self.identifier()
        parts = [first_name]
        last_span = first_span
        while self.match_symbol("."):
            part, last_span = self.identifier()
            parts.append(part)
        return ".".join(parts), self.cover(first_span, last_span)

    def parse_type(self):
        self.type_depth += 1
        try:
            if self.type_depth > _MAX_PARSE_DEPTH:
                self.error("E_PARSE_DEPTH", f"type nesting exceeds {_MAX_PARSE_DEPTH}")
            token = self.current
            if token[0] != "IDENT":
                self.error("E_EXPECTED_TYPE", "expected a type name", token)
            self.advance()
            if token[1] == "Rat":
                return RAT
            if token[1] == "GaussianRat":
                return GAUSSIAN_RAT
            if token[1] == "Bool":
                return BOOL
            if token[1] == "Fn":
                self.expect_symbol("(")
                domain = self.parse_type()
                self.expect_symbol(",")
                codomain = self.parse_type()
                self.expect_symbol(")")
                return FunctionType(domain, codomain)
            self.error("E_UNKNOWN_TYPE", f"unknown type {token[1]!r}", token)
        finally:
            self.type_depth -= 1

    def parse_module(self):
        start = self.expect_keyword("module")
        module_name, _ = self.module_path()
        self.expect_symbol(";")

        imports = []
        while self.match_keyword("import"):
            import_start = self.tokens[self.index - 1]
            imported_name, _ = self.module_path()
            import_end = self.expect_symbol(";")
            imports.append(ImportDeclaration(
                imported_name, self.cover(import_start[2], import_end[2])
            ))

        declarations = []
        seen_declarations = {}
        while self.current[0] == "IDENT" and self.current[1] in ("let", "fn"):
            declaration = self.parse_declaration()
            previous = seen_declarations.get(declaration.name)
            if previous is not None:
                raise ParseError(Diagnostic(
                    "E_DUPLICATE_DECLARATION",
                    f"duplicate declaration {declaration.name!r}",
                    declaration.span, previous,
                ))
            seen_declarations[declaration.name] = declaration.span
            declarations.append(declaration)

        run_expression = None
        if self.match_keyword("run"):
            run_expression = self.parse_expression()
            self.expect_symbol(";")

        if self.current[0] != "EOF":
            self.error(
                "E_UNEXPECTED_TOKEN",
                f"unexpected token {self.current[1]!r}; imports precede declarations and run is last",
            )

        return ModuleAst(
            module_name, tuple(imports), tuple(declarations),
            run_expression, self.cover(start[2], self.current[2]),
        )

    def parse_declaration(self):
        start = self.current
        if self.match_keyword("let"):
            name, _ = self.identifier()
            self.expect_symbol(":")
            declared_type = self.parse_type()
            self.expect_symbol("=")
            value = self.parse_expression()
            end = self.expect_symbol(";")
            return ValueDeclaration(
                name, declared_type, value, self.cover(start[2], end[2])
            )

        self.expect_keyword("fn")
        name, _ = self.identifier()
        self.expect_symbol("(")
        parameter, _ = self.identifier()
        self.expect_symbol(":")
        parameter_type = self.parse_type()
        self.expect_symbol(")")
        self.expect_symbol("->")
        result_type = self.parse_type()
        self.expect_symbol("=")
        body = self.parse_expression()
        end = self.expect_symbol(";")
        return FunctionDeclaration(
            name, parameter, parameter_type, result_type, body,
            self.cover(start[2], end[2]),
        )

    def parse_expression(self, minimum_precedence: int = 0):
        self.expression_depth += 1
        try:
            if self.expression_depth > _MAX_PARSE_DEPTH:
                self.error("E_PARSE_DEPTH", f"expression nesting exceeds {_MAX_PARSE_DEPTH}")
            return self._parse_expression(minimum_precedence)
        finally:
            self.expression_depth -= 1

    def _parse_expression(self, minimum_precedence: int):
        if self.match_keyword("lambda"):
            start = self.tokens[self.index - 1]
            parameter, _ = self.identifier()
            self.expect_symbol(":")
            parameter_type = self.parse_type()
            self.expect_symbol("=>")
            body = self.parse_expression()
            left = LambdaExpr(parameter, parameter_type, body, self.cover(start[2], body.span))
        elif self.match_keyword("let"):
            start = self.tokens[self.index - 1]
            name, _ = self.identifier()
            self.expect_symbol(":")
            declared_type = self.parse_type()
            self.expect_symbol("=")
            value = self.parse_expression()
            self.expect_keyword("in")
            body = self.parse_expression()
            left = LocalLetExpr(name, declared_type, value, body, self.cover(start[2], body.span))
        else:
            left = self.parse_prefix()

        while True:
            if (
                self.current[0] == "SYMBOL"
                and self.current[1] == "("
                and 30 >= minimum_precedence
            ):
                self.advance()
                if self.current[0] == "SYMBOL" and self.current[1] == ")":
                    self.error("E_EXPECTED_EXPRESSION", "function call requires one argument")
                argument = self.parse_expression()
                end = self.expect_symbol(")")
                left = CallExpr(left, argument, self.cover(left.span, end[2]))
                continue

            operator = self.current[1] if self.current[0] == "SYMBOL" else None
            precedence = _PRECEDENCE.get(operator)
            if precedence is None or precedence < minimum_precedence:
                break
            self.advance()
            right = self.parse_expression(precedence + 1)
            left = BinaryExpr(operator, left, right, self.cover(left.span, right.span))
        return left

    def parse_prefix(self):
        token = self.current
        if self.match_symbol("-"):
            if self.current[0] != "NUMBER":
                self.error(
                    "E_INVALID_UNARY_MINUS",
                    "unary minus applies only to a rational literal",
                )
            number = self.advance()
            return NumberExpr(-self.parse_fraction(number), self.cover(token[2], number[2]))

        if token[0] == "NUMBER":
            self.advance()
            return NumberExpr(self.parse_fraction(token), token[2])
        if self.match_keyword("true"):
            return BooleanExpr(True, token[2])
        if self.match_keyword("false"):
            return BooleanExpr(False, token[2])
        if self.match_symbol("("):
            start = token[2]
            expression = self.parse_expression()
            end = self.expect_symbol(")")
            return replace(expression, span=self.cover(start, end[2]))
        if token[0] == "IDENT" and token[1] not in _KEYWORDS:
            name, span = self.identifier()
            return NameExpr(name, span)

        self.error(
            "E_EXPECTED_EXPRESSION",
            "expected a rational literal, boolean, name, lambda, let, or parenthesized expression",
            token,
        )

    @staticmethod
    def parse_fraction(token) -> Fraction:
        literal = token[1]
        digit_count = sum(char.isdigit() for char in literal)
        if digit_count > _MAX_NUMERIC_DIGITS:
            raise ParseError(Diagnostic(
                "E_NUMERIC_LITERAL_LIMIT",
                f"numeric literal exceeds {_MAX_NUMERIC_DIGITS} digits",
                token[2],
            ))
        try:
            if "/" in literal:
                numerator_text, denominator_text = literal.split("/", 1)
                denominator = _decimal_integer(denominator_text)
                if denominator == 0:
                    raise ZeroDivisionError
                return Fraction(_decimal_integer(numerator_text), denominator)
            return Fraction(_decimal_integer(literal), 1)
        except (ValueError, ZeroDivisionError) as exc:
            raise ParseError(Diagnostic(
                "E_INVALID_RATIONAL",
                "rational literal must have a nonzero denominator",
                token[2],
            )) from exc


def _decimal_integer(digits: str) -> int:
    """Parse bounded decimal digits without depending on Python's string limit."""
    value = 0
    for offset in range(0, len(digits), 9):
        chunk = digits[offset:offset + 9]
        value = value * (10 ** len(chunk)) + int(chunk)
    return value


def _validate_expression_depth(expression) -> None:
    """Bound AST depth even for long left-associative operator chains."""
    pending = [(expression, 1)]
    while pending:
        node, depth = pending.pop()
        if depth > _MAX_PARSE_DEPTH:
            raise ParseError(Diagnostic(
                "E_PARSE_DEPTH",
                f"expression AST depth exceeds {_MAX_PARSE_DEPTH}",
                node.span,
            ))
        if isinstance(node, BinaryExpr):
            pending.append((node.left, depth + 1))
            pending.append((node.right, depth + 1))
        elif isinstance(node, CallExpr):
            pending.append((node.function, depth + 1))
            pending.append((node.argument, depth + 1))
        elif isinstance(node, LambdaExpr):
            pending.append((node.body, depth + 1))
        elif isinstance(node, LocalLetExpr):
            pending.append((node.value, depth + 1))
            pending.append((node.body, depth + 1))
        elif not isinstance(node, (NumberExpr, BooleanExpr, NameExpr)):
            raise TypeError(f"unknown expression node: {type(node).__name__}")


def parse_module(source: str, source_name: str = "<source>") -> ModuleAst:
    """Parse one Arithion v0.1 module; name/import resolution is a later phase."""
    if not isinstance(source, str):
        raise TypeError("source must be text")
    if not isinstance(source_name, str):
        raise TypeError("source_name must be text")

    if len(source) > _MAX_SOURCE_CHARS:
        last_newline = source.rfind("\n")
        end_line = source.count("\n") + 1
        end_column = len(source) - last_newline
        raise ParseError(Diagnostic(
            "E_SOURCE_SIZE",
            f"source exceeds {_MAX_SOURCE_CHARS} characters",
            SourceSpan(source_name, 0, len(source), 1, 1, end_line, end_column),
        ))

    lexer = _Lexer(source, source_name)
    parser = _Parser(lexer.lex())
    try:
        module = parser.parse_module()
        for declaration in module.declarations:
            expression = declaration.value if isinstance(declaration, ValueDeclaration) else declaration.body
            _validate_expression_depth(expression)
        if module.run_expression is not None:
            _validate_expression_depth(module.run_expression)
        return module
    except RecursionError as exc:
        raise ParseError(Diagnostic(
            "E_PARSE_DEPTH",
            f"parser recursion exceeds the supported nesting limit {_MAX_PARSE_DEPTH}",
            parser.current[2],
        )) from exc
