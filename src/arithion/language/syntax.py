"""Immutable source AST nodes, source spans, and structured diagnostics."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from arithion.core.types import Type


@dataclass(frozen=True)
class SourceSpan:
    source: str
    start: int
    end: int
    line: int
    column: int
    end_line: int
    end_column: int


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    span: SourceSpan
    previous_span: SourceSpan | None = None


class LanguageError(Exception):
    def __init__(self, diagnostic: Diagnostic):
        self.diagnostic = diagnostic
        super().__init__(
            f"{diagnostic.code} at {diagnostic.span.source}:"
            f"{diagnostic.span.line}:{diagnostic.span.column}: {diagnostic.message}"
        )


class ParseError(LanguageError):
    """A source file cannot be parsed according to language v0.1."""


class ResolutionError(LanguageError):
    """A module or name cannot be resolved in the explicit source set."""


class ElaborationError(LanguageError):
    """A source expression cannot be lowered to a well-typed core term."""


@dataclass(frozen=True)
class NumberExpr:
    value: Fraction
    span: SourceSpan


@dataclass(frozen=True)
class BooleanExpr:
    value: bool
    span: SourceSpan


@dataclass(frozen=True)
class NameExpr:
    name: str
    span: SourceSpan


@dataclass(frozen=True)
class BinaryExpr:
    operator: str
    left: Expression
    right: Expression
    span: SourceSpan


@dataclass(frozen=True)
class CallExpr:
    function: Expression
    argument: Expression
    span: SourceSpan


@dataclass(frozen=True)
class LambdaExpr:
    parameter: str
    parameter_type: Type
    body: Expression
    span: SourceSpan


@dataclass(frozen=True)
class LocalLetExpr:
    name: str
    declared_type: Type
    value: Expression
    body: Expression
    span: SourceSpan


Expression = (
    NumberExpr | BooleanExpr | NameExpr | BinaryExpr | CallExpr
    | LambdaExpr | LocalLetExpr
)


@dataclass(frozen=True)
class ImportDeclaration:
    module_name: str
    span: SourceSpan


@dataclass(frozen=True)
class ValueDeclaration:
    name: str
    declared_type: Type
    value: Expression
    span: SourceSpan


@dataclass(frozen=True)
class FunctionDeclaration:
    name: str
    parameter: str
    parameter_type: Type
    result_type: Type
    body: Expression
    span: SourceSpan


Declaration = ValueDeclaration | FunctionDeclaration


@dataclass(frozen=True)
class ModuleAst:
    name: str
    imports: tuple[ImportDeclaration, ...]
    declarations: tuple[Declaration, ...]
    run_expression: Expression | None
    span: SourceSpan


@dataclass(frozen=True)
class CompiledProgram:
    root_module: str
    module_order: tuple[str, ...]
    term: object
    result_type: Type
