"""Deterministic module resolution and typed lowering into the existing core IR."""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
import heapq

from arithion.core import (
    Add, ApplyFunction, BOOL, Const, Equal, FunctionType, Lambda, Let, Mul,
    TypeCheckError, Var, evaluate, infer, rational,
)
from arithion.core.names import validate_identifier
from arithion.core.types import Type
from arithion.language.parser import parse_module
from arithion.language.syntax import (
    BinaryExpr, BooleanExpr, CallExpr, CompiledProgram, Declaration,
    Diagnostic, ElaborationError, Expression, FunctionDeclaration,
    LambdaExpr, LocalLetExpr, ModuleAst, NameExpr, NumberExpr,
    ResolutionError, SourceSpan, ValueDeclaration,
)

_MAX_REACHABLE_MODULES = 128
_MAX_SOURCE_MAP_ENTRIES = 4096
_MAX_TOTAL_SOURCE_CHARS = 8_000_000
_MAX_TOTAL_DECLARATIONS = 256
_RESERVED_WORDS = frozenset({
    "module", "import", "let", "fn", "run", "lambda", "in", "true", "false"
})


def _synthetic_span(source: str = "<sources>") -> SourceSpan:
    return SourceSpan(source, 0, 0, 1, 1, 1, 1)


def _fail(error_type, code: str, message: str, span: SourceSpan,
          previous_span: SourceSpan | None = None):
    raise error_type(Diagnostic(code, message, span, previous_span))


def _valid_module_name(name: str) -> bool:
    if not isinstance(name, str) or not name:
        return False
    for part in name.split("."):
        if part in _RESERVED_WORDS:
            return False
        try:
            validate_identifier(part)
        except ValueError:
            return False
    return True


def _free_names(expression: Expression) -> set[str]:
    if isinstance(expression, (NumberExpr, BooleanExpr)):
        return set()
    if isinstance(expression, NameExpr):
        return {expression.name}
    if isinstance(expression, BinaryExpr):
        return _free_names(expression.left) | _free_names(expression.right)
    if isinstance(expression, CallExpr):
        return _free_names(expression.function) | _free_names(expression.argument)
    if isinstance(expression, LambdaExpr):
        return _free_names(expression.body) - {expression.parameter}
    if isinstance(expression, LocalLetExpr):
        return _free_names(expression.value) | (
            _free_names(expression.body) - {expression.name}
        )
    raise TypeError(f"unknown source expression node: {type(expression).__name__}")


def _free_name_span(expression: Expression, target: str,
                    bound: frozenset[str] = frozenset()) -> SourceSpan | None:
    if isinstance(expression, NameExpr):
        return expression.span if expression.name == target and target not in bound else None
    if isinstance(expression, (NumberExpr, BooleanExpr)):
        return None
    if isinstance(expression, BinaryExpr):
        return _free_name_span(expression.left, target, bound) or _free_name_span(
            expression.right, target, bound
        )
    if isinstance(expression, CallExpr):
        return _free_name_span(expression.function, target, bound) or _free_name_span(
            expression.argument, target, bound
        )
    if isinstance(expression, LambdaExpr):
        return _free_name_span(expression.body, target, bound | {expression.parameter})
    if isinstance(expression, LocalLetExpr):
        return _free_name_span(expression.value, target, bound) or _free_name_span(
            expression.body, target, bound | {expression.name}
        )
    raise TypeError(f"unknown source expression node: {type(expression).__name__}")


def _all_identifiers(expression: Expression) -> set[str]:
    if isinstance(expression, (NumberExpr, BooleanExpr)):
        return set()
    if isinstance(expression, NameExpr):
        return {expression.name}
    if isinstance(expression, BinaryExpr):
        return _all_identifiers(expression.left) | _all_identifiers(expression.right)
    if isinstance(expression, CallExpr):
        return _all_identifiers(expression.function) | _all_identifiers(expression.argument)
    if isinstance(expression, LambdaExpr):
        return {expression.parameter} | _all_identifiers(expression.body)
    if isinstance(expression, LocalLetExpr):
        return (
            {expression.name}
            | _all_identifiers(expression.value)
            | _all_identifiers(expression.body)
        )
    raise TypeError(f"unknown source expression node: {type(expression).__name__}")


def _declaration_body_and_bound(declaration: Declaration):
    if isinstance(declaration, ValueDeclaration):
        return declaration.value, frozenset()
    if isinstance(declaration, FunctionDeclaration):
        return declaration.body, frozenset({declaration.parameter})
    raise TypeError(f"unknown declaration node: {type(declaration).__name__}")


def _module_identifiers(module: ModuleAst) -> set[str]:
    result = set(module.name.split("."))
    for imported in module.imports:
        result.update(imported.module_name.split("."))
    for declaration in module.declarations:
        result.add(declaration.name)
        expression, bound = _declaration_body_and_bound(declaration)
        result.update(bound)
        result.update(_all_identifiers(expression))
    if module.run_expression is not None:
        result.update(_all_identifiers(module.run_expression))
    return result


def _make_symbol(module_name: str, declaration_name: str, used: set[str]) -> str:
    digest = hashlib.sha256(
        f"{module_name}\0{declaration_name}".encode("utf-8")
    ).hexdigest()
    for length in range(20, 65, 4):
        candidate = f"_arithion_{digest[:length]}"
        if candidate not in used:
            used.add(candidate)
            return candidate
    counter = 0
    while True:
        candidate = f"_arithion_{digest}_{counter}"
        if candidate not in used:
            used.add(candidate)
            return candidate
        counter += 1


def _load_reachable_modules(
    sources: Mapping[str, str], root_module: str
) -> tuple[dict[str, ModuleAst], tuple[str, ...]]:
    modules: dict[str, ModuleAst] = {}
    states: dict[str, int] = {}
    stack: list[str] = []
    order: list[str] = []
    total_chars = 0

    def visit(module_name: str, import_span: SourceSpan | None = None) -> None:
        nonlocal total_chars
        state = states.get(module_name, 0)
        if state == 2:
            return
        if state == 1:
            start = stack.index(module_name)
            cycle = stack[start:] + [module_name]
            previous_module = stack[-1]
            _fail(
                ResolutionError, "E_IMPORT_CYCLE",
                "cyclic module import: " + " -> ".join(cycle),
                import_span or modules[module_name].span,
                modules[previous_module].span,
            )

        source = sources.get(module_name)
        if source is None:
            _fail(
                ResolutionError, "E_MODULE_NOT_FOUND",
                f"module {module_name!r} was not supplied in the source mapping",
                import_span or _synthetic_span(),
            )
        if len(modules) >= _MAX_REACHABLE_MODULES:
            _fail(
                ResolutionError, "E_MODULE_LIMIT",
                f"reachable module count exceeds {_MAX_REACHABLE_MODULES}",
                import_span or _synthetic_span(),
            )
        total_chars += len(source)
        if total_chars > _MAX_TOTAL_SOURCE_CHARS:
            _fail(
                ResolutionError, "E_SOURCE_SET_SIZE",
                f"reachable source text exceeds {_MAX_TOTAL_SOURCE_CHARS} characters",
                import_span or _synthetic_span(),
            )

        states[module_name] = 1
        stack.append(module_name)
        module = parse_module(source, module_name)
        if module.name != module_name:
            _fail(
                ResolutionError, "E_MODULE_NAME_MISMATCH",
                f"source declares module {module.name!r}, but it was supplied as {module_name!r}",
                module.span,
            )
        if module_name != root_module and module.run_expression is not None:
            _fail(
                ElaborationError, "E_IMPORTED_MODULE_RUN",
                "an imported module must not contain a run expression",
                module.run_expression.span,
            )
        modules[module_name] = module

        seen: dict[str, SourceSpan] = {}
        for imported in module.imports:
            if imported.module_name in seen:
                _fail(
                    ResolutionError, "E_DUPLICATE_IMPORT",
                    f"module {imported.module_name!r} is imported more than once",
                    imported.span, seen[imported.module_name],
                )
            seen[imported.module_name] = imported.span

        for imported in sorted(module.imports, key=lambda item: item.module_name):
            visit(imported.module_name, imported.span)

        stack.pop()
        states[module_name] = 2
        order.append(module_name)

    visit(root_module)
    return modules, tuple(order)


def _build_symbols(modules: Mapping[str, ModuleAst]) -> dict[str, dict[str, str]]:
    used: set[str] = set()
    for module in modules.values():
        used.update(_module_identifiers(module))
    result: dict[str, dict[str, str]] = {}
    for module_name in sorted(modules):
        names: dict[str, str] = {}
        for declaration in sorted(modules[module_name].declarations, key=lambda d: d.name):
            names[declaration.name] = _make_symbol(module_name, declaration.name, used)
        result[module_name] = names
    return result


def _build_namespaces(
    modules: Mapping[str, ModuleAst],
    symbols: Mapping[str, Mapping[str, str]],
    module_order: tuple[str, ...],
) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for module_name in module_order:
        module = modules[module_name]
        namespace: dict[str, str] = {}
        origins: dict[str, SourceSpan] = {}
        for imported in sorted(module.imports, key=lambda item: item.module_name):
            for declaration in sorted(
                modules[imported.module_name].declarations, key=lambda d: d.name
            ):
                name = declaration.name
                if name in namespace:
                    _fail(
                        ResolutionError, "E_AMBIGUOUS_IMPORT",
                        f"name {name!r} is exported by more than one directly imported module",
                        imported.span, origins[name],
                    )
                namespace[name] = symbols[imported.module_name][name]
                origins[name] = declaration.span
        for declaration in module.declarations:
            if declaration.name in namespace:
                _fail(
                    ResolutionError, "E_IMPORT_SHADOWING",
                    f"local declaration {declaration.name!r} conflicts with a directly imported name",
                    declaration.span, origins[declaration.name],
                )
            namespace[declaration.name] = symbols[module_name][declaration.name]
        result[module_name] = namespace
    return result


def _ordered_declarations(
    module: ModuleAst, namespace: Mapping[str, str]
) -> tuple[Declaration, ...]:
    declarations = {item.name: item for item in module.declarations}
    local_names = set(declarations)
    dependencies: dict[str, set[str]] = {}

    for declaration in module.declarations:
        expression, bound = _declaration_body_and_bound(declaration)
        free = _free_names(expression) - set(bound)
        unresolved = sorted(free - namespace.keys())
        if unresolved:
            name = unresolved[0]
            _fail(
                ResolutionError, "E_UNRESOLVED_NAME",
                f"name {name!r} is not declared or imported in module {module.name!r}",
                _free_name_span(expression, name, bound) or expression.span,
            )
        dependencies[declaration.name] = free & local_names

    remaining = {name: set(required) for name, required in dependencies.items()}
    dependents: dict[str, set[str]] = {name: set() for name in declarations}
    for name, required in dependencies.items():
        for dependency in required:
            dependents[dependency].add(name)

    ready = [name for name, required in remaining.items() if not required]
    heapq.heapify(ready)
    ordered: list[Declaration] = []
    while ready:
        name = heapq.heappop(ready)
        ordered.append(declarations[name])
        for dependent in sorted(dependents[name]):
            remaining[dependent].discard(name)
            if not remaining[dependent]:
                heapq.heappush(ready, dependent)

    if len(ordered) != len(declarations):
        blocked = {name for name, required in remaining.items() if required}
        state: dict[str, int] = {}
        path: list[str] = []

        def find_cycle(name: str) -> list[str] | None:
            mark = state.get(name, 0)
            if mark == 1:
                return path[path.index(name):] + [name]
            if mark == 2:
                return None
            state[name] = 1
            path.append(name)
            for dependency in sorted(dependencies[name] & blocked):
                found = find_cycle(dependency)
                if found is not None:
                    return found
            path.pop()
            state[name] = 2
            return None

        cycle = None
        for name in sorted(blocked):
            cycle = find_cycle(name)
            if cycle is not None:
                break
        if cycle is None:
            cycle = sorted(blocked)[:1] * 2
        _fail(
            ResolutionError, "E_DECLARATION_CYCLE",
            "cyclic declaration dependency: " + " -> ".join(cycle),
            declarations[cycle[0]].span,
            declarations[cycle[-2]].span,
        )
    return tuple(ordered)


def _lower_expression(
    expression: Expression,
    namespace: Mapping[str, str],
    global_types: Mapping[str, Type],
    local_types: Mapping[str, Type] | None = None,
):
    locals_ = {} if local_types is None else dict(local_types)

    if isinstance(expression, NumberExpr):
        return rational(expression.value)
    if isinstance(expression, BooleanExpr):
        return Const(expression.value, BOOL)
    if isinstance(expression, NameExpr):
        if expression.name in locals_:
            return Var(expression.name)
        symbol = namespace.get(expression.name)
        if symbol is None or symbol not in global_types:
            _fail(
                ResolutionError, "E_UNRESOLVED_NAME",
                f"name {expression.name!r} is not available in the current module scope",
                expression.span,
            )
        return Var(symbol)
    if isinstance(expression, BinaryExpr):
        left = _lower_expression(expression.left, namespace, global_types, locals_)
        right = _lower_expression(expression.right, namespace, global_types, locals_)
        constructor = {"+": Add, "*": Mul, "==": Equal}.get(expression.operator)
        if constructor is None:
            _fail(
                ElaborationError, "E_UNSUPPORTED_OPERATOR",
                f"operator {expression.operator!r} is not supported by the typed core",
                expression.span,
            )
        return constructor(left, right)
    if isinstance(expression, CallExpr):
        return ApplyFunction(
            _lower_expression(expression.function, namespace, global_types, locals_),
            _lower_expression(expression.argument, namespace, global_types, locals_),
        )
    if isinstance(expression, LambdaExpr):
        nested = dict(locals_)
        nested[expression.parameter] = expression.parameter_type
        body = _lower_expression(expression.body, namespace, global_types, nested)
        return Lambda(expression.parameter, expression.parameter_type, body)
    if isinstance(expression, LocalLetExpr):
        value = _lower_expression(expression.value, namespace, global_types, locals_)
        try:
            value_type = infer(value, {**global_types, **locals_})
        except TypeCheckError as exc:
            _fail(ElaborationError, "E_LOCAL_VALUE_TYPE", str(exc), expression.value.span)
        if value_type != expression.declared_type:
            _fail(
                ElaborationError, "E_LOCAL_ANNOTATION_MISMATCH",
                f"local {expression.name!r} declares {expression.declared_type!r}, "
                f"but its value has type {value_type!r}",
                expression.span,
            )
        nested = dict(locals_)
        nested[expression.name] = expression.declared_type
        body = _lower_expression(expression.body, namespace, global_types, nested)
        return Let(expression.name, value, body)

    _fail(
        ElaborationError, "E_UNSUPPORTED_EXPRESSION",
        f"unsupported source expression {type(expression).__name__}",
        expression.span,
    )


def compile_sources(sources: Mapping[str, str], root_module: str) -> CompiledProgram:
    """Resolve an explicit source set and lower its root to checked core IR.

    Imports expose declarations from direct imports only. There is no filesystem
    lookup or transitive re-export. Module/declaration order and generated
    binding identifiers are deterministic for the same source set.
    """
    if not isinstance(sources, Mapping):
        raise TypeError("sources must be a mapping from module paths to source text")
    if not sources:
        raise ValueError("sources must contain at least one module")
    if len(sources) > _MAX_SOURCE_MAP_ENTRIES:
        raise ValueError(f"source mapping exceeds {_MAX_SOURCE_MAP_ENTRIES} entries")
    if not _valid_module_name(root_module):
        raise ValueError("root_module must be a dotted ASCII module path")

    normalized: dict[str, str] = {}
    for module_name, source in sources.items():
        if not _valid_module_name(module_name):
            raise ValueError(f"invalid module path {module_name!r}")
        if not isinstance(source, str):
            raise TypeError(f"source for module {module_name!r} must be text")
        normalized[module_name] = source

    modules, module_order = _load_reachable_modules(normalized, root_module)
    declaration_count = sum(len(module.declarations) for module in modules.values())
    if declaration_count > _MAX_TOTAL_DECLARATIONS:
        _fail(
            ResolutionError, "E_DECLARATION_LIMIT",
            f"reachable declaration count exceeds {_MAX_TOTAL_DECLARATIONS}",
            modules[root_module].span,
        )

    symbols = _build_symbols(modules)
    namespaces = _build_namespaces(modules, symbols, module_order)
    compiled: list[tuple[str, object]] = []
    global_types: dict[str, Type] = {}

    for module_name in module_order:
        module = modules[module_name]
        namespace = namespaces[module_name]
        for declaration in _ordered_declarations(module, namespace):
            if isinstance(declaration, ValueDeclaration):
                term = _lower_expression(declaration.value, namespace, global_types)
                expected_type = declaration.declared_type
            elif isinstance(declaration, FunctionDeclaration):
                body = _lower_expression(
                    declaration.body, namespace, global_types,
                    {declaration.parameter: declaration.parameter_type},
                )
                term = Lambda(declaration.parameter, declaration.parameter_type, body)
                expected_type = FunctionType(
                    declaration.parameter_type, declaration.result_type
                )
            else:
                raise TypeError(f"unknown declaration node: {type(declaration).__name__}")

            try:
                actual_type = infer(term, global_types)
            except TypeCheckError as exc:
                _fail(ElaborationError, "E_DECLARATION_TYPE", str(exc), declaration.span)
            if actual_type != expected_type:
                _fail(
                    ElaborationError, "E_DECLARATION_TYPE_MISMATCH",
                    f"declaration {declaration.name!r} declares {expected_type!r}, "
                    f"but its expression has type {actual_type!r}",
                    declaration.span,
                )

            symbol = symbols[module_name][declaration.name]
            compiled.append((symbol, term))
            global_types[symbol] = actual_type

    root = modules[root_module]
    if root.run_expression is None:
        _fail(
            ElaborationError, "E_MISSING_RUN",
            f"root module {root_module!r} has no run expression",
            root.span,
        )

    unresolved = sorted(_free_names(root.run_expression) - namespaces[root_module].keys())
    if unresolved:
        name = unresolved[0]
        _fail(
            ResolutionError, "E_UNRESOLVED_NAME",
            f"name {name!r} is not declared or imported in root module {root_module!r}",
            _free_name_span(root.run_expression, name) or root.run_expression.span,
        )

    run_term = _lower_expression(
        root.run_expression, namespaces[root_module], global_types
    )
    try:
        result_type = infer(run_term, global_types)
    except TypeCheckError as exc:
        _fail(ElaborationError, "E_RUN_TYPE", str(exc), root.run_expression.span)

    lowered = run_term
    for symbol, term in reversed(compiled):
        lowered = Let(symbol, term, lowered)

    try:
        lowered_type = infer(lowered)
    except TypeCheckError as exc:
        _fail(ElaborationError, "E_LOWERED_PROGRAM_TYPE", str(exc), root.span)
    if lowered_type != result_type:
        _fail(
            ElaborationError, "E_LOWERED_RESULT_MISMATCH",
            f"lowered program has type {lowered_type!r}; expected {result_type!r}",
            root.span,
        )
    return CompiledProgram(root_module, module_order, lowered, result_type)


def evaluate_program(program: CompiledProgram):
    """Evaluate a compiled program after checking its recorded result type."""
    if not isinstance(program, CompiledProgram):
        raise TypeError("program must be a CompiledProgram")
    actual_type = infer(program.term)
    if actual_type != program.result_type:
        raise TypeError(
            f"compiled program records result type {program.result_type!r}, "
            f"but its term has type {actual_type!r}"
        )
    return evaluate(program.term)
