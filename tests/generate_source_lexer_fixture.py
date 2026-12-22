"""Generate cross-implementation Python/Lean lexer conformance fixtures."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from arithion.language.parser import _Lexer
from arithion.language.syntax import ParseError


PYTHON_313_WHITESPACE = (
    9, 10, 11, 12, 13, 28, 29, 30, 31, 32, 133, 160, 5760,
    8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201,
    8202, 8232, 8233, 8239, 8287, 12288,
)


def span_record(span) -> dict[str, object]:
    return {
        "start": span.start,
        "end": span.end,
        "line": span.line,
        "column": span.column,
        "end_line": span.end_line,
        "end_column": span.end_column,
    }


def make_cases() -> list[dict[str, object]]:
    whitespace_source = "a" + "".join(
        chr(codepoint) + "b" for codepoint in PYTHON_313_WHITESPACE
    )
    sources = [
        ("basic", "module app.main;\nrun 1/2+_name(3);\n"),
        ("all_python_313_whitespace", whitespace_source),
        ("mixed_line_endings", "a\r\n\tb\u2028c\r d"),
        ("comment_cr_is_not_line_end", "# comment\rstill hidden\nx"),
        ("comment_without_final_lf", "a # trailing comment\r"),
        ("greedy_symbols", "a->b=>c==d; (x)"),
        ("contiguous_rationals", "12/034 5 6 8/9"),
        ("non_ascii_non_whitespace", "a\u200bb"),
        ("invalid_slash_spacing", "5/ 6"),
        ("astral_codepoint_offset", "a😀"),
    ]

    cases: list[dict[str, object]] = []
    for name, source in sources:
        try:
            tokens = _Lexer(source, name).lex()
        except ParseError as error:
            diagnostic = error.diagnostic
            cases.append({
                "name": name,
                "source": source,
                "tokens": [],
                "error": {
                    "code": diagnostic.code,
                    "span": span_record(diagnostic.span),
                    "codepoint": ord(source[diagnostic.span.start]),
                },
            })
            continue
        cases.append({
            "name": name,
            "source": source,
            "tokens": [
                {
                    "kind": kind,
                    "value": value,
                    "span": span_record(span),
                }
                for kind, value, span in tokens
            ],
        })
    return cases


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: generate_source_lexer_fixture.py OUTPUT_PATH")
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(
        {"version": 1, "cases": make_cases()},
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    output.write_text(raw, encoding="utf-8")
    if output.read_text(encoding="utf-8") != raw:
        raise RuntimeError("source lexer fixture was not written exactly")


if __name__ == "__main__":
    main()
