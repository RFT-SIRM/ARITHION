"""Regression tests for the explicit Python 3.13 source-lexer contract."""

from __future__ import annotations

import unittest

from arithion.language.parser import _Lexer
from arithion.language.syntax import ParseError


PYTHON_313_WHITESPACE = (
    9, 10, 11, 12, 13, 28, 29, 30, 31, 32, 133, 160, 5760,
    8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201,
    8202, 8232, 8233, 8239, 8287, 12288,
)


class PythonLexerContractTests(unittest.TestCase):
    def test_python_313_isspace_codepoint_set_is_explicit(self):
        observed = tuple(
            codepoint
            for codepoint in range(0x110000)
            if chr(codepoint).isspace()
        )
        self.assertEqual(observed, PYTHON_313_WHITESPACE)

    def test_every_whitespace_codepoint_separates_tokens(self):
        source = "a" + "".join(
            chr(codepoint) + "b" for codepoint in PYTHON_313_WHITESPACE
        )
        tokens = _Lexer(source, "all-whitespace.ar").lex()
        self.assertEqual([kind for kind, _, _ in tokens], ["IDENT"] * 30 + ["EOF"])
        self.assertEqual([value for _, value, _ in tokens[:-1]], ["a"] + ["b"] * 29)

    def test_only_lf_advances_the_source_line(self):
        source = "a\r\n\tb\u2028c\r d"
        tokens = _Lexer(source, "line-endings.ar").lex()
        records = [(value, span.start, span.end, span.line, span.column)
                   for kind, value, span in tokens if kind != "EOF"]
        self.assertEqual(
            records,
            [
                ("a", 0, 1, 1, 1),
                ("b", 4, 5, 2, 2),
                ("c", 6, 7, 2, 4),
                ("d", 9, 10, 2, 7),
            ],
        )

    def test_comment_ends_at_lf_not_at_carriage_return_or_unicode_separator(self):
        source = "# first\rstill comment\u2028still comment\nx"
        tokens = _Lexer(source, "comment.ar").lex()
        self.assertEqual([(kind, value) for kind, value, _ in tokens],
                         [("IDENT", "x"), ("EOF", "")])
        self.assertEqual((tokens[0][2].start, tokens[0][2].line, tokens[0][2].column),
                         (36, 2, 1))

    def test_non_ascii_non_whitespace_is_rejected_at_its_codepoint_offset(self):
        with self.assertRaises(ParseError) as raised:
            _Lexer("a\u200bb", "zero-width.ar").lex()
        diagnostic = raised.exception.diagnostic
        self.assertEqual(diagnostic.code, "E_UNEXPECTED_CHARACTER")
        self.assertEqual((diagnostic.span.start, diagnostic.span.end), (1, 2))

    def test_astral_character_counts_as_one_python_source_offset(self):
        with self.assertRaises(ParseError) as raised:
            _Lexer("a😀", "astral.ar").lex()
        self.assertEqual(raised.exception.diagnostic.span.start, 1)
        self.assertEqual(raised.exception.diagnostic.span.end, 2)

    def test_lone_surrogate_is_not_a_unicode_scalar_source_character(self):
        with self.assertRaises(ParseError) as raised:
            _Lexer("a\\ud800b", "surrogate.ar").lex()
        self.assertEqual(raised.exception.diagnostic.code, "E_UNEXPECTED_CHARACTER")
        self.assertEqual(raised.exception.diagnostic.span.start, 1)


if __name__ == "__main__":
    unittest.main()
