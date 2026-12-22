"""Public source AST and parser for Arithion language v0.1."""

from arithion.language.parser import parse_module
from arithion.language.syntax import (
    BinaryExpr, BooleanExpr, CallExpr, Declaration, Diagnostic,
    FunctionDeclaration, ImportDeclaration, LambdaExpr, LanguageError,
    LocalLetExpr, ModuleAst, NameExpr, NumberExpr, ParseError, SourceSpan,
    ValueDeclaration,
)

__all__ = [
    "parse_module", "BinaryExpr", "BooleanExpr", "CallExpr", "Declaration",
    "Diagnostic", "FunctionDeclaration", "ImportDeclaration", "LambdaExpr",
    "LanguageError", "LocalLetExpr", "ModuleAst", "NameExpr", "NumberExpr",
    "ParseError", "SourceSpan", "ValueDeclaration",
]
