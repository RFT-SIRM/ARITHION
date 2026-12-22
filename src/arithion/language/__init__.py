"""Public parser, source AST, module compiler, and execution API."""

from arithion.language.compiler import compile_sources, evaluate_program
from arithion.language.parser import parse_module
from arithion.language.syntax import (
    BinaryExpr, BooleanExpr, CallExpr, CompiledProgram, Declaration,
    Diagnostic, ElaborationError, FunctionDeclaration, ImportDeclaration,
    LambdaExpr, LanguageError, LocalLetExpr, ModuleAst, NameExpr, NumberExpr,
    ParseError, ResolutionError, SourceSpan, ValueDeclaration,
)

__all__ = [
    "parse_module", "compile_sources", "evaluate_program",
    "BinaryExpr", "BooleanExpr", "CallExpr", "CompiledProgram",
    "Declaration", "Diagnostic", "ElaborationError", "FunctionDeclaration",
    "ImportDeclaration", "LambdaExpr", "LanguageError", "LocalLetExpr",
    "ModuleAst", "NameExpr", "NumberExpr", "ParseError", "ResolutionError",
    "SourceSpan", "ValueDeclaration",
]
