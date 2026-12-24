"""Canonical export of resolver order certificates."""

from __future__ import annotations

from collections.abc import Mapping

from arithion.core.types import BoolType, FunctionType, GaussianRatType, RatType, Type
from arithion.language import compiler
from arithion.language.syntax import (
    BinaryExpr,
    BooleanExpr,
    CallExpr,
    Declaration,
    FunctionDeclaration,
    LambdaExpr,
    LocalLetExpr,
    NameExpr,
    NumberExpr,
    ValueDeclaration,
)

_CERTIFICATE_VERSION = 2
_NAME_ENCODING = "sorted-global-declarations-then-lexical-binder-paths-with-source-spellings-v2"
_BinderKey = tuple[str, str, tuple[str, ...]]


def _type_record(value: Type) -> dict[str, object]:
    if isinstance(value, RatType):
        return {"tag": "rat"}
    if isinstance(value, GaussianRatType):
        return {"tag": "gaussianRat"}
    if isinstance(value, BoolType):
        return {"tag": "bool"}
    if isinstance(value, FunctionType):
        return {
            "tag": "function",
            "domain": _type_record(value.domain),
            "codomain": _type_record(value.codomain),
        }
    raise TypeError(f"unsupported source-language type: {type(value).__name__}")


def _collect_expression_binders(
    expression: object,
    module_name: str,
    declaration_name: str,
    path: tuple[str, ...],
    result: dict[_BinderKey, str],
) -> None:
    if isinstance(expression, (NumberExpr, BooleanExpr, NameExpr)):
        return
    if isinstance(expression, BinaryExpr):
        _collect_expression_binders(
            expression.left, module_name, declaration_name, path + ("left",), result
        )
        _collect_expression_binders(
            expression.right, module_name, declaration_name, path + ("right",), result
        )
        return
    if isinstance(expression, CallExpr):
        _collect_expression_binders(
            expression.function, module_name, declaration_name, path + ("function",), result
        )
        _collect_expression_binders(
            expression.argument, module_name, declaration_name, path + ("argument",), result
        )
        return
    if isinstance(expression, LambdaExpr):
        result[(module_name, declaration_name, path + ("lambda_parameter",))] = expression.parameter
        _collect_expression_binders(
            expression.body, module_name, declaration_name, path + ("lambda_body",), result
        )
        return
    if isinstance(expression, LocalLetExpr):
        result[(module_name, declaration_name, path + ("let_name",))] = expression.name
        _collect_expression_binders(
            expression.value, module_name, declaration_name, path + ("let_value",), result
        )
        _collect_expression_binders(
            expression.body, module_name, declaration_name, path + ("let_body",), result
        )
        return
    raise TypeError(f"unsupported source expression node: {type(expression).__name__}")


def _collect_declaration_binders(
    module_name: str,
    declaration: Declaration,
    result: dict[_BinderKey, str],
) -> None:
    if isinstance(declaration, ValueDeclaration):
        _collect_expression_binders(declaration.value, module_name, declaration.name, (), result)
    elif isinstance(declaration, FunctionDeclaration):
        result[(module_name, declaration.name, ("function_parameter",))] = declaration.parameter
        _collect_expression_binders(
            declaration.body, module_name, declaration.name, ("function_body",), result
        )
    else:
        raise TypeError(f"unsupported declaration node: {type(declaration).__name__}")


def _expression_record(
    expression: object,
    namespace: Mapping[str, str],
    global_ids: Mapping[str, int],
    binder_ids: Mapping[_BinderKey, int],
    module_name: str,
    declaration_name: str,
    path: tuple[str, ...],
    lexical: Mapping[str, int] | None = None,
) -> dict[str, object]:
    scope = {} if lexical is None else dict(lexical)

    if isinstance(expression, NumberExpr):
        value = expression.value
        return {
            "tag": "rational",
            "numerator": str(value.numerator),
            "denominator": str(value.denominator),
        }
    if isinstance(expression, BooleanExpr):
        return {"tag": "boolean", "value": expression.value}
    if isinstance(expression, NameExpr):
        if expression.name in scope:
            name_id = scope[expression.name]
        else:
            symbol = namespace.get(expression.name)
            if symbol is None or symbol not in global_ids:
                raise ValueError(f"unresolved source name in certificate: {expression.name!r}")
            name_id = global_ids[symbol]
        return {"tag": "variable", "name": name_id, "spelling": expression.name}
    if isinstance(expression, BinaryExpr):
        tags = {"+": "add", "*": "multiply", "==": "equal"}
        tag = tags.get(expression.operator)
        if tag is None:
            raise TypeError(f"unsupported source operator: {expression.operator!r}")
        return {
            "tag": tag,
            "left": _expression_record(
                expression.left, namespace, global_ids, binder_ids,
                module_name, declaration_name, path + ("left",), scope,
            ),
            "right": _expression_record(
                expression.right, namespace, global_ids, binder_ids,
                module_name, declaration_name, path + ("right",), scope,
            ),
        }
    if isinstance(expression, CallExpr):
        return {
            "tag": "apply",
            "function": _expression_record(
                expression.function, namespace, global_ids, binder_ids,
                module_name, declaration_name, path + ("function",), scope,
            ),
            "argument": _expression_record(
                expression.argument, namespace, global_ids, binder_ids,
                module_name, declaration_name, path + ("argument",), scope,
            ),
        }
    if isinstance(expression, LambdaExpr):
        key = (module_name, declaration_name, path + ("lambda_parameter",))
        binder_id = binder_ids[key]
        nested = dict(scope)
        nested[expression.parameter] = binder_id
        return {
            "tag": "lambda",
            "parameter": binder_id,
            "domain": _type_record(expression.parameter_type),
            "body": _expression_record(
                expression.body, namespace, global_ids, binder_ids,
                module_name, declaration_name, path + ("lambda_body",), nested,
            ),
        }
    if isinstance(expression, LocalLetExpr):
        value = _expression_record(
            expression.value, namespace, global_ids, binder_ids,
            module_name, declaration_name, path + ("let_value",), scope,
        )
        key = (module_name, declaration_name, path + ("let_name",))
        binder_id = binder_ids[key]
        nested = dict(scope)
        nested[expression.name] = binder_id
        body = _expression_record(
            expression.body, namespace, global_ids, binder_ids,
            module_name, declaration_name, path + ("let_body",), nested,
        )
        return {
            "tag": "letIn",
            "name": binder_id,
            "type": _type_record(expression.declared_type),
            "value": value,
            "body": body,
        }
    raise TypeError(f"unsupported source expression node: {type(expression).__name__}")


def _declaration_record(
    module_name: str,
    declaration: Declaration,
    namespace: Mapping[str, str],
    global_ids: Mapping[str, int],
    binder_ids: Mapping[_BinderKey, int],
) -> dict[str, object]:
    name_id = global_ids[namespace[declaration.name]]
    if isinstance(declaration, ValueDeclaration):
        kind = "value"
        source_type = declaration.declared_type
        value = _expression_record(
            declaration.value, namespace, global_ids, binder_ids,
            module_name, declaration.name, (),
        )
    elif isinstance(declaration, FunctionDeclaration):
        kind = "function"
        source_type = FunctionType(declaration.parameter_type, declaration.result_type)
        binder_key = (module_name, declaration.name, ("function_parameter",))
        parameter_id = binder_ids[binder_key]
        body = _expression_record(
            declaration.body, namespace, global_ids, binder_ids,
            module_name, declaration.name, ("function_body",),
            {declaration.parameter: parameter_id},
        )
        value = {
            "tag": "lambda",
            "parameter": parameter_id,
            "domain": _type_record(declaration.parameter_type),
            "body": body,
        }
    else:
        raise TypeError(f"unsupported declaration node: {type(declaration).__name__}")
    return {
        "name": name_id,
        "declaration": declaration.name,
        "kind": kind,
        "type": _type_record(source_type),
        "value": value,
    }


def export_resolver_order_certificate(
    sources: Mapping[str, str],
    root_module: str,
) -> dict[str, object]:
    """Build a deterministic JSON-compatible certificate for every reachable module.

    The certificate records name identifiers, exact local dependency edges,
    and the resolver's dependency-ordered declarations. It does not type-check
    declarations; compile_sources remains responsible for elaboration and
    type checking. Imports are represented as already-resolved external names.
    """
    if not isinstance(sources, Mapping):
        raise TypeError("sources must be a mapping from module paths to source text")
    if not sources:
        raise ValueError("sources must contain at least one module")
    if len(sources) > compiler._MAX_SOURCE_MAP_ENTRIES:
        raise ValueError(
            f"source mapping exceeds {compiler._MAX_SOURCE_MAP_ENTRIES} entries"
        )
    if not compiler._valid_module_name(root_module):
        raise ValueError("root_module must be a dotted ASCII module path")

    normalized: dict[str, str] = {}
    for module_name, source_text in sources.items():
        if not compiler._valid_module_name(module_name):
            raise ValueError(f"invalid module path {module_name!r}")
        if not isinstance(source_text, str):
            raise TypeError(f"source for module {module_name!r} must be text")
        normalized[module_name] = source_text

    modules, module_order = compiler._load_reachable_modules(normalized, root_module)
    declaration_count = sum(len(module.declarations) for module in modules.values())
    if declaration_count > compiler._MAX_TOTAL_DECLARATIONS:
        compiler._fail(
            compiler.ResolutionError,
            "E_DECLARATION_LIMIT",
            f"reachable declaration count exceeds {compiler._MAX_TOTAL_DECLARATIONS}",
            modules[root_module].span,
        )

    symbols = compiler._build_symbols(modules)
    namespaces = compiler._build_namespaces(modules, symbols, module_order)
    global_keys = sorted(
        (module_name, declaration_name)
        for module_name, module_symbols in symbols.items()
        for declaration_name in module_symbols
    )

    binder_spellings: dict[_BinderKey, str] = {}
    for module_name in module_order:
        for declaration in modules[module_name].declarations:
            _collect_declaration_binders(module_name, declaration, binder_spellings)

    global_ids = {
        symbols[module_name][declaration_name]: index
        for index, (module_name, declaration_name) in enumerate(global_keys)
    }
    binder_ids = {
        key: len(global_keys) + index
        for index, key in enumerate(sorted(binder_spellings))
    }

    name_table: list[dict[str, object]] = []
    for module_name in sorted(symbols):
        for declaration_name, symbol in sorted(symbols[module_name].items()):
            name_table.append({
                "id": global_ids[symbol],
                "kind": "global",
                "module": module_name,
                "declaration": declaration_name,
            })
    for key, name_id in sorted(binder_ids.items(), key=lambda item: item[1]):
        module_name, declaration_name, path = key
        name_table.append({
            "id": name_id,
            "kind": "binder",
            "module": module_name,
            "declaration": declaration_name,
            "path": list(path),
            "spelling": binder_spellings[key],
        })

    certificates: list[dict[str, object]] = []
    for module_name in module_order:
        module = modules[module_name]
        namespace = namespaces[module_name]
        declarations = tuple(sorted(module.declarations, key=lambda item: item.name))
        ordered = compiler._ordered_declarations(module, namespace)

        external_symbols: list[str] = []
        for imported in sorted(module.imports, key=lambda item: item.module_name):
            for imported_declaration in sorted(
                modules[imported.module_name].declarations, key=lambda item: item.name
            ):
                external_symbols.append(
                    symbols[imported.module_name][imported_declaration.name]
                )

        declared_records = [
            _declaration_record(module_name, declaration, namespace, global_ids, binder_ids)
            for declaration in declarations
        ]
        ordered_records = [
            _declaration_record(module_name, declaration, namespace, global_ids, binder_ids)
            for declaration in ordered
        ]

        edges: list[list[int]] = []
        local_names = {declaration.name for declaration in declarations}
        for dependent in declarations:
            expression, bound = compiler._declaration_body_and_bound(dependent)
            free_names = compiler._free_names(expression) - set(bound)
            for dependency in declarations:
                if dependency.name in free_names & local_names:
                    edges.append([
                        global_ids[symbols[module_name][dependency.name]],
                        global_ids[symbols[module_name][dependent.name]],
                    ])

        certificates.append({
            "module": module_name,
            "imports": [
                imported.module_name
                for imported in sorted(module.imports, key=lambda item: item.module_name)
            ],
            "external_names": [global_ids[symbol] for symbol in external_symbols],
            "declarations": declared_records,
            "certificate": {
                "declared_nodes": [
                    global_ids[symbols[module_name][declaration.name]]
                    for declaration in declarations
                ],
                "dependency_edges": edges,
                "ordered_declarations": ordered_records,
            },
        })

    root = modules[root_module]
    if root.run_expression is not None:
        unresolved = sorted(
            compiler._free_names(root.run_expression) - namespaces[root_module].keys()
        )
        if unresolved:
            name = unresolved[0]
            compiler._fail(
                compiler.ResolutionError,
                "E_UNRESOLVED_NAME",
                f"name {name!r} is not declared or imported in root module {root_module!r}",
                compiler._free_name_span(root.run_expression, name) or root.run_expression.span,
            )

    return {
        "version": _CERTIFICATE_VERSION,
        "name_encoding": _NAME_ENCODING,
        "root_module": root_module,
        "module_order": list(module_order),
        "name_table": name_table,
        "modules": certificates,
    }



def export_source_program_certificate(
    sources: Mapping[str, str],
    root_module: str,
) -> dict[str, object]:
    """Export a separately versioned typed source-program certificate.

    The embedded resolver certificate remains byte-for-byte the v2 payload.
    This envelope adds the root run expression, its inferred result type, and
    canonical binder records local to the run expression.
    """
    if not isinstance(sources, Mapping):
        raise TypeError("sources must be a mapping from module paths to source text")
    normalized = dict(sources)
    compiled = compiler.compile_sources(normalized, root_module)
    resolver = export_resolver_order_certificate(normalized, root_module)

    modules, module_order = compiler._load_reachable_modules(normalized, root_module)
    root = modules[root_module]
    if root.run_expression is None:
        raise ValueError("root module has no run expression")

    symbols = compiler._build_symbols(modules)
    global_keys = sorted(
        (module_name, declaration_name)
        for module_name, module_symbols in symbols.items()
        for declaration_name in module_symbols
    )
    global_ids = {
        symbols[module_name][declaration_name]: index
        for index, (module_name, declaration_name) in enumerate(global_keys)
    }

    # Preserve all v2 binder identifiers exactly. Run-local binders occupy a
    # fresh suffix, ordered by their structural paths.
    binder_ids: dict[_BinderKey, int] = {}
    for entry in resolver["name_table"]:
        if entry["kind"] == "binder":
            key = (
                entry["module"],
                entry["declaration"],
                tuple(entry["path"]),
            )
            binder_ids[key] = entry["id"]

    run_binders: dict[_BinderKey, str] = {}
    _collect_expression_binders(
        root.run_expression, root_module, "$run", (), run_binders
    )
    ordered_run_keys = sorted(run_binders)
    first_run_id = len(resolver["name_table"])
    for offset, key in enumerate(ordered_run_keys):
        binder_ids[key] = first_run_id + offset

    root_run = _expression_record(
        root.run_expression,
        compiler._build_namespaces(modules, symbols, module_order)[root_module],
        global_ids,
        binder_ids,
        root_module,
        "$run",
        (),
    )
    run_binder_records = [
        {
            "id": first_run_id + offset,
            "kind": "binder",
            "module": module_name,
            "declaration": declaration_name,
            "path": list(path),
            "spelling": run_binders[(module_name, declaration_name, path)],
        }
        for offset, (module_name, declaration_name, path) in enumerate(ordered_run_keys)
    ]

    return {
        "version": 1,
        "program_encoding": "source-program-v1-with-root-run",
        "resolver_certificate": resolver,
        "root_run": root_run,
        "root_run_type": _type_record(compiled.result_type),
        "run_binders": run_binder_records,
    }
