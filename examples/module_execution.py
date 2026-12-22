"""Compile and execute a two-module Arithion program."""

from fractions import Fraction

from arithion.language import compile_sources, evaluate_program

SOURCES = {
    "math.core": "module math.core; fn twice(x: Rat) -> Rat = x+x;",
    "app.main": (
        "module app.main; import math.core; "
        "let answer: Rat = twice(21); run answer;"
    ),
}

if __name__ == "__main__":
    program = compile_sources(SOURCES, "app.main")
    result = evaluate_program(program)
    assert result == Fraction(42)
    print(result)
