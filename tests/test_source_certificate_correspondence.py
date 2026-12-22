"""Independent Python-AST to resolver-certificate correspondence oracle."""

from __future__ import annotations

from collections.abc import Mapping
import unittest

from arithion.core.types import RAT, BoolType, FunctionType, GaussianRatType, RatType, Type
from arithion.language import (
    compile_sources,
    evaluate_program,
    export_resolver_order_certificate,
    parse_module,
)
from arithion.language.compiler import (
    _build_namespaces,
    _build_symbols,
    _load_reachable_modules,
)
from arithion.language.syntax import (
    BinaryExpr,
    BooleanExpr,
    CallExpr,
    FunctionDeclaration,
    LambdaExpr,
    LocalLetExpr,
    NameExpr,
    NumberExpr,
    ValueDeclaration,
)
from resolver_order_ast_fixtures import (
    AST_CORRESPONDENCE_ROOT,
    AST_CORRESPONDENCE_SOURCES,
)


def _reachable_asts(
    sources: Mapping[str, str], root_module: str
) -> tuple[dict[str, object], tuple[str, ...]]:
    """Parse reachable modules and independently compute sorted-import DFS order."""
    modules: dict[str, object] = {}
    states: dict[str, int] = {}
    ordered: list[str] = []

    def visit(module_name: str) -> None:
        state = states.get(module_name, 0)
        if state == 2:
            return
        if state == 1:
            raise AssertionError(f"fixture unexpectedly contains an import cycle at {module_name}")
        if module_name not in sources:
            raise AssertionError(f"fixture omits reachable module {module_name}")
        module = parse_module(sources[module_name], source_name=module_name)
        if module.name != module_name:
            raise AssertionError(
                f"module path/name mismatch: {module_name!r} vs {module.name!r}"
            )
        modules[module_name] = module
        states[module_name] = 1
        for imported in sorted(module.imports, key=lambda item: item.module_name):
            visit(imported.module_name)
        states[module_name] = 2
        ordered.append(module_name)

    visit(root_module)
    return modules, tuple(ordered)


def _type_record(source_type: Type) -> dict[str, object]:
    if isinstance(source_type, RatType):
        return {"tag": "rat"}
    if isinstance(source_type, GaussianRatType):
        return {"tag": "gaussianRat"}
    if isinstance(source_type, BoolType):
        return {"tag": "bool"}
    if isinstance(source_type, FunctionType):
        return {
            "tag": "function",
            "domain": _type_record(source_type.domain),
            "codomain": _type_record(source_type.codomain),
        }
    raise AssertionError(f"unhandled source type: {type(source_type).__name__}")


def _walk_expression(expression):
    yield expression
    if isinstance(expression, BinaryExpr):
        yield from _walk_expression(expression.left)
        yield from _walk_expression(expression.right)
    elif isinstance(expression, CallExpr):
        yield from _walk_expression(expression.function)
        yield from _walk_expression(expression.argument)
    elif isinstance(expression, LambdaExpr):
        yield from _walk_expression(expression.body)
    elif isinstance(expression, LocalLetExpr):
        yield from _walk_expression(expression.value)
        yield from _walk_expression(expression.body)
    elif not isinstance(expression, (NumberExpr, BooleanExpr, NameExpr)):
        raise AssertionError(f"unhandled expression node: {type(expression).__name__}")


def _binder_sites(modules, module_order):
    sites: dict[tuple[str, str, tuple[str, ...]], str] = {}

    def visit(expression, module_name, declaration_name, path):
        if isinstance(expression, (NumberExpr, BooleanExpr, NameExpr)):
            return
        if isinstance(expression, BinaryExpr):
            visit(expression.left, module_name, declaration_name, path + ("left",))
            visit(expression.right, module_name, declaration_name, path + ("right",))
            return
        if isinstance(expression, CallExpr):
            visit(
                expression.function, module_name, declaration_name, path + ("function",)
            )
            visit(
                expression.argument, module_name, declaration_name, path + ("argument",)
            )
            return
        if isinstance(expression, LambdaExpr):
            key = (module_name, declaration_name, path + ("lambda_parameter",))
            if key in sites:
                raise AssertionError(f"duplicate AST binder site: {key}")
            sites[key] = expression.parameter
            visit(
                expression.body, module_name, declaration_name, path + ("lambda_body",)
            )
            return
        if isinstance(expression, LocalLetExpr):
            key = (module_name, declaration_name, path + ("let_name",))
            if key in sites:
                raise AssertionError(f"duplicate AST binder site: {key}")
            sites[key] = expression.name
            visit(expression.value, module_name, declaration_name, path + ("let_value",))
            visit(expression.body, module_name, declaration_name, path + ("let_body",))
            return
        raise AssertionError(f"unhandled expression node: {type(expression).__name__}")

    for module_name in module_order:
        module = modules[module_name]
        for declaration in module.declarations:
            if isinstance(declaration, FunctionDeclaration):
                key = (module_name, declaration.name, ("function_parameter",))
                if key in sites:
                    raise AssertionError(f"duplicate AST binder site: {key}")
                sites[key] = declaration.parameter
                visit(
                    declaration.body, module_name, declaration.name, ("function_body",)
                )
            elif isinstance(declaration, ValueDeclaration):
                visit(declaration.value, module_name, declaration.name, ())
            else:
                raise AssertionError(
                    f"unhandled declaration: {type(declaration).__name__}"
                )
    return sites


def _free_names(expression) -> set[str]:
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
    raise AssertionError(f"unhandled expression node: {type(expression).__name__}")


def _visible_namespaces(modules, module_order):
    namespaces: dict[str, dict[str, tuple[str, str]]] = {}
    for module_name in module_order:
        module = modules[module_name]
        visible: dict[str, tuple[str, str]] = {}
        for imported in sorted(module.imports, key=lambda item: item.module_name):
            owner = imported.module_name
            for declaration in sorted(modules[owner].declarations, key=lambda item: item.name):
                if declaration.name in visible:
                    raise AssertionError(
                        f"fixture has ambiguous imported name {declaration.name!r}"
                    )
                visible[declaration.name] = (owner, declaration.name)
        for declaration in module.declarations:
            if declaration.name in visible:
                raise AssertionError(
                    f"fixture local declaration shadows import {declaration.name!r}"
                )
            visible[declaration.name] = (module_name, declaration.name)
        namespaces[module_name] = visible
    return namespaces


def _project_ast_expression(
    expression,
    module_name,
    declaration_name,
    path,
    namespace,
    global_ids,
    binder_ids,
    lexical=None,
):
    scope = {} if lexical is None else dict(lexical)

    if isinstance(expression, NumberExpr):
        return {
            "tag": "rational",
            "numerator": str(expression.value.numerator),
            "denominator": str(expression.value.denominator),
        }
    if isinstance(expression, BooleanExpr):
        return {"tag": "boolean", "value": expression.value}
    if isinstance(expression, NameExpr):
        if expression.name in scope:
            identifier = scope[expression.name]
        else:
            owner = namespace[expression.name]
            identifier = global_ids[owner]
        return {
            "tag": "variable",
            "name": identifier,
            "spelling": expression.name,
        }
    if isinstance(expression, BinaryExpr):
        tags = {"+": "add", "*": "multiply", "==": "equal"}
        tag = tags.get(expression.operator)
        if tag is None:
            raise AssertionError(f"unhandled AST operator: {expression.operator!r}")
        return {
            "tag": tag,
            "left": _project_ast_expression(
                expression.left, module_name, declaration_name, path + ("left",),
                namespace, global_ids, binder_ids, scope,
            ),
            "right": _project_ast_expression(
                expression.right, module_name, declaration_name, path + ("right",),
                namespace, global_ids, binder_ids, scope,
            ),
        }
    if isinstance(expression, CallExpr):
        return {
            "tag": "apply",
            "function": _project_ast_expression(
                expression.function, module_name, declaration_name, path + ("function",),
                namespace, global_ids, binder_ids, scope,
            ),
            "argument": _project_ast_expression(
                expression.argument, module_name, declaration_name, path + ("argument",),
                namespace, global_ids, binder_ids, scope,
            ),
        }
    if isinstance(expression, LambdaExpr):
        key = (module_name, declaration_name, path + ("lambda_parameter",))
        identifier = binder_ids[key]
        nested = dict(scope)
        nested[expression.parameter] = identifier
        return {
            "tag": "lambda",
            "parameter": identifier,
            "domain": _type_record(expression.parameter_type),
            "body": _project_ast_expression(
                expression.body, module_name, declaration_name, path + ("lambda_body",),
                namespace, global_ids, binder_ids, nested,
            ),
        }
    if isinstance(expression, LocalLetExpr):
        value = _project_ast_expression(
            expression.value, module_name, declaration_name, path + ("let_value",),
            namespace, global_ids, binder_ids, scope,
        )
        key = (module_name, declaration_name, path + ("let_name",))
        identifier = binder_ids[key]
        nested = dict(scope)
        nested[expression.name] = identifier
        body = _project_ast_expression(
            expression.body, module_name, declaration_name, path + ("let_body",),
            namespace, global_ids, binder_ids, nested,
        )
        return {
            "tag": "letIn",
            "name": identifier,
            "type": _type_record(expression.declared_type),
            "value": value,
            "body": body,
        }
    raise AssertionError(f"unhandled expression node: {type(expression).__name__}")


def _project_ast_declaration(
    module_name, declaration, namespace, global_ids, binder_ids
):
    name_id = global_ids[(module_name, declaration.name)]
    if isinstance(declaration, ValueDeclaration):
        return {
            "name": name_id,
            "declaration": declaration.name,
            "kind": "value",
            "type": _type_record(declaration.declared_type),
            "value": _project_ast_expression(
                declaration.value, module_name, declaration.name, (),
                namespace, global_ids, binder_ids,
            ),
        }
    if isinstance(declaration, FunctionDeclaration):
        binder_key = (module_name, declaration.name, ("function_parameter",))
        parameter_id = binder_ids[binder_key]
        return {
            "name": name_id,
            "declaration": declaration.name,
            "kind": "function",
            "type": _type_record(
                FunctionType(declaration.parameter_type, declaration.result_type)
            ),
            "value": {
                "tag": "lambda",
                "parameter": parameter_id,
                "domain": _type_record(declaration.parameter_type),
                "body": _project_ast_expression(
                    declaration.body, module_name, declaration.name, ("function_body",),
                    namespace, global_ids, binder_ids,
                    {declaration.parameter: parameter_id},
                ),
            },
        }
    raise AssertionError(f"unhandled declaration node: {type(declaration).__name__}")


def _expected_dependency_edges(module_name, declarations, global_ids):
    ordered_declarations = sorted(declarations, key=lambda item: item.name)
    local_names = {item.name for item in ordered_declarations}
    dependencies = {}
    for declaration in ordered_declarations:
        expression = (
            declaration.value
            if isinstance(declaration, ValueDeclaration)
            else declaration.body
        )
        bound = (
            set()
            if isinstance(declaration, ValueDeclaration)
            else {declaration.parameter}
        )
        dependencies[declaration.name] = (_free_names(expression) - bound) & local_names
    return [
        [global_ids[(module_name, dependency.name)], global_ids[(module_name, dependent.name)]]
        for dependent in ordered_declarations
        for dependency in ordered_declarations
        if dependency.name in dependencies[dependent.name]
    ]


def _expected_module_order_and_namespace(sources, root_module):
    modules, module_order = _reachable_asts(sources, root_module)
    return modules, module_order, _visible_namespaces(modules, module_order)


class PythonAstCertificateCorrespondenceTests(unittest.TestCase):
    def test_independent_ast_projection_matches_every_serialized_source_record(self):
        modules, module_order, namespaces = _expected_module_order_and_namespace(
            AST_CORRESPONDENCE_SOURCES, AST_CORRESPONDENCE_ROOT
        )
        certificate = export_resolver_order_certificate(
            AST_CORRESPONDENCE_SOURCES, AST_CORRESPONDENCE_ROOT
        )

        self.assertEqual(certificate["version"], 2)
        self.assertEqual(certificate["root_module"], AST_CORRESPONDENCE_ROOT)
        self.assertEqual(certificate["module_order"], list(module_order))
        self.assertEqual(
            module_order, ("arith.base", "deep.base", "extra.gauss", "app.main")
        )
        self.assertNotIn("unused.lib", modules)
        self.assertNotIn("unused.lib", certificate["module_order"])

        global_keys = sorted(
            (module_name, declaration.name)
            for module_name in module_order
            for declaration in modules[module_name].declarations
        )
        global_entries = [
            entry for entry in certificate["name_table"] if entry["kind"] == "global"
        ]
        self.assertEqual(
            [
                (entry["module"], entry["declaration"], entry["id"])
                for entry in global_entries
            ],
            [
                (module_name, declaration_name, index)
                for index, (module_name, declaration_name) in enumerate(global_keys)
            ],
        )
        global_ids = {
            (entry["module"], entry["declaration"]): entry["id"]
            for entry in global_entries
        }

        binder_spellings = _binder_sites(modules, module_order)
        binder_keys = sorted(binder_spellings)
        binder_entries = [
            entry for entry in certificate["name_table"] if entry["kind"] == "binder"
        ]
        global_count = len(global_entries)
        self.assertEqual(
            [
                (
                    entry["module"], entry["declaration"], tuple(entry["path"]),
                    entry["spelling"], entry["id"],
                )
                for entry in binder_entries
            ],
            [
                (module_name, declaration_name, path, binder_spellings[(module_name, declaration_name, path)],
                 global_count + index)
                for index, (module_name, declaration_name, path) in enumerate(binder_keys)
            ],
        )
        binder_ids = {
            (entry["module"], entry["declaration"], tuple(entry["path"])): entry["id"]
            for entry in binder_entries
        }
        nested_lambda_binders = [
            entry for entry in binder_entries
            if entry["module"] == AST_CORRESPONDENCE_ROOT
            and entry["declaration"] == "nestedShadow"
        ]
        self.assertEqual(
            [tuple(entry["path"]) for entry in nested_lambda_binders],
            [
                ("function", "lambda_body", "function", "lambda_parameter"),
                ("function", "lambda_parameter"),
            ],
        )
        self.assertEqual([entry["spelling"] for entry in nested_lambda_binders], ["x", "x"])
        self.assertEqual(len({entry["id"] for entry in nested_lambda_binders}), 2)

        nested_let_binders = [
            entry for entry in binder_entries
            if entry["module"] == AST_CORRESPONDENCE_ROOT
            and entry["declaration"] == "letShadow"
        ]
        self.assertEqual(
            [tuple(entry["path"]) for entry in nested_let_binders],
            [("let_body", "let_name"), ("let_name",)],
        )
        self.assertEqual([entry["spelling"] for entry in nested_let_binders], ["x", "x"])
        self.assertEqual(len({entry["id"] for entry in nested_let_binders}), 2)

        all_ids = [entry["id"] for entry in certificate["name_table"]]
        self.assertEqual(sorted(all_ids), list(range(len(all_ids))))

        module_records = certificate["modules"]
        self.assertEqual([record["module"] for record in module_records], list(module_order))
        namespace_by_module = namespaces
        self.assertIn("deepValue", namespace_by_module["extra.gauss"])
        self.assertNotIn("deepValue", namespace_by_module["app.main"])
        self.assertIn("inherited", namespace_by_module["app.main"])
        module_record_by_name = {
            record["module"]: record for record in module_records
        }
        deep_value_id = global_ids[("deep.base", "deepValue")]
        self.assertEqual(
            module_record_by_name["extra.gauss"]["external_names"],
            [deep_value_id],
        )
        self.assertNotIn(
            deep_value_id, module_record_by_name["app.main"]["external_names"]
        )
        self.assertIn(
            global_ids[("extra.gauss", "inherited")],
            module_record_by_name["app.main"]["external_names"],
        )
        observed_expression_nodes = set()
        observed_type_forms = set()

        def record_type_forms(source_type):
            if isinstance(source_type, RatType):
                observed_type_forms.add("rat")
            elif isinstance(source_type, GaussianRatType):
                observed_type_forms.add("gaussianRat")
            elif isinstance(source_type, BoolType):
                observed_type_forms.add("bool")
            elif isinstance(source_type, FunctionType):
                observed_type_forms.add("function")
                record_type_forms(source_type.domain)
                record_type_forms(source_type.codomain)
            else:
                raise AssertionError(f"unhandled source type: {type(source_type).__name__}")

        for module_name, module_record in zip(module_order, module_records):
            module = modules[module_name]
            namespace = namespaces[module_name]
            declarations = sorted(module.declarations, key=lambda item: item.name)

            self.assertEqual(
                module_record["imports"],
                sorted(item.module_name for item in module.imports),
            )
            expected_external_names = [
                global_ids[(imported.module_name, declaration.name)]
                for imported in sorted(module.imports, key=lambda item: item.module_name)
                for declaration in sorted(
                    modules[imported.module_name].declarations, key=lambda item: item.name
                )
            ]
            self.assertEqual(module_record["external_names"], expected_external_names)

            expected_records = [
                _project_ast_declaration(
                    module_name, declaration, namespace, global_ids, binder_ids
                )
                for declaration in declarations
            ]
            self.assertEqual(module_record["declarations"], expected_records)

            module_certificate = module_record["certificate"]
            self.assertEqual(
                module_certificate["declared_nodes"],
                [global_ids[(module_name, declaration.name)] for declaration in declarations],
            )
            self.assertEqual(
                module_certificate["dependency_edges"],
                _expected_dependency_edges(module_name, declarations, global_ids),
            )
            expected_by_name = {
                record["declaration"]: record for record in expected_records
            }
            ordered_records = module_certificate["ordered_declarations"]
            self.assertEqual(len(ordered_records), len(expected_records))
            self.assertEqual(
                {record["declaration"]: record for record in ordered_records},
                expected_by_name,
            )
            ordered_names = [record["declaration"] for record in ordered_records]
            positions = {name: index for index, name in enumerate(ordered_names)}
            for dependency_id, dependent_id in module_certificate["dependency_edges"]:
                dependency_name = next(
                    key[1] for key, value in global_ids.items() if value == dependency_id
                )
                dependent_name = next(
                    key[1] for key, value in global_ids.items() if value == dependent_id
                )
                self.assertLess(positions[dependency_name], positions[dependent_name])

            for declaration in module.declarations:
                if isinstance(declaration, ValueDeclaration):
                    record_type_forms(declaration.declared_type)
                    expressions = [declaration.value]
                else:
                    record_type_forms(declaration.parameter_type)
                    record_type_forms(declaration.result_type)
                    expressions = [declaration.body]
                for expression in expressions:
                    for node in _walk_expression(expression):
                        observed_expression_nodes.add(type(node))
                        if isinstance(node, LambdaExpr):
                            record_type_forms(node.parameter_type)
                        elif isinstance(node, LocalLetExpr):
                            record_type_forms(node.declared_type)
                        elif isinstance(node, NameExpr):
                            self.assertEqual(node.span.source, module_name)
                            self.assertGreaterEqual(node.span.start, 0)
                            self.assertLessEqual(node.span.end, len(AST_CORRESPONDENCE_SOURCES[module_name]))

        self.assertEqual(
            observed_expression_nodes,
            {
                NumberExpr, BooleanExpr, NameExpr, BinaryExpr,
                CallExpr, LambdaExpr, LocalLetExpr,
            },
        )
        self.assertEqual(observed_type_forms, {"rat", "gaussianRat", "bool", "function"})

        root = modules[AST_CORRESPONDENCE_ROOT]
        self.assertIsInstance(root.run_expression, CallExpr)
        self.assertTrue(
            _free_names(root.run_expression).issubset(namespaces[AST_CORRESPONDENCE_ROOT])
        )
        # v2 serializes declarations and imports, but deliberately has no run-expression field.
        self.assertNotIn("run", module_records[-1])

        declarations_by_name = {
            declaration.name: declaration
            for declaration in root.declarations
        }
        associativity = declarations_by_name["associativity"].value
        self.assertIsInstance(associativity, BinaryExpr)
        self.assertEqual(associativity.operator, "+")
        self.assertIsInstance(associativity.left, BinaryExpr)
        self.assertEqual(associativity.left.operator, "+")
        precedence = declarations_by_name["precedence"].value
        self.assertIsInstance(precedence, BinaryExpr)
        self.assertEqual(precedence.operator, "+")
        self.assertIsInstance(precedence.right, BinaryExpr)
        self.assertEqual(precedence.right.operator, "*")
        grouping = declarations_by_name["grouping"].value
        self.assertIsInstance(grouping, BinaryExpr)
        self.assertEqual(grouping.operator, "*")
        self.assertIsInstance(grouping.left, BinaryExpr)
        self.assertEqual(grouping.left.operator, "+")
        repeated_calls = declarations_by_name["repeatedCalls"].value
        self.assertIsInstance(repeated_calls, CallExpr)
        self.assertIsInstance(repeated_calls.function, NameExpr)
        self.assertEqual(repeated_calls.function.name, "scale")
        self.assertIsInstance(repeated_calls.argument, CallExpr)
        self.assertIsInstance(repeated_calls.argument.function, NameExpr)
        self.assertEqual(repeated_calls.argument.function.name, "scale")

        nested_shadow = declarations_by_name["nestedShadow"].value
        self.assertIsInstance(nested_shadow, CallExpr)
        self.assertIsInstance(nested_shadow.function, LambdaExpr)
        inner_call = nested_shadow.function.body
        self.assertIsInstance(inner_call, CallExpr)
        self.assertIsInstance(inner_call.function, LambdaExpr)
        self.assertEqual(inner_call.function.parameter, "x")
        self.assertEqual(nested_shadow.function.parameter, "x")

        let_shadow = declarations_by_name["letShadow"].value
        self.assertIsInstance(let_shadow, LocalLetExpr)
        self.assertIsInstance(let_shadow.body, LocalLetExpr)
        self.assertEqual(let_shadow.name, let_shadow.body.name)

        lambda_in_let = declarations_by_name["lambdaInLet"].value
        self.assertIsInstance(lambda_in_let, LocalLetExpr)
        self.assertIsInstance(lambda_in_let.value, CallExpr)
        self.assertIsInstance(lambda_in_let.value.function, LambdaExpr)

        equality_chain = declarations_by_name["equalityChain"].value
        self.assertIsInstance(equality_chain, BinaryExpr)
        self.assertEqual(equality_chain.operator, "==")
        self.assertIsInstance(equality_chain.left, BinaryExpr)
        self.assertIsInstance(equality_chain.right, BinaryExpr)

        # The same source map is well-typed and the omitted run expression elaborates.
        compiled = compile_sources(AST_CORRESPONDENCE_SOURCES, AST_CORRESPONDENCE_ROOT)
        self.assertEqual(compiled.root_module, AST_CORRESPONDENCE_ROOT)
        self.assertEqual(compiled.result_type, RAT)



class GeneratedNamespaceCorrespondenceTests(unittest.TestCase):
    def test_generated_module_graphs_match_independent_namespace_oracle(self):
        for module_count in range(1, 9):
            sources = {
                "base.shared": "module base.shared; let seed: Rat=1;"
            }
            for index in range(module_count):
                sources[f"lib.m{index}"] = (
                    f"module lib.m{index}; import base.shared; "
                    f"let offset{index}: Rat=seed+{index}; "
                    f"fn inc{index}(value: Rat)->Rat="
                    f"let value: Rat=value+offset{index} in value;"
                )
            imports = "".join(
                f"import lib.m{index};" for index in range(module_count)
            )
            calls = "+".join(
                f"inc{index}(0)" for index in range(module_count)
            )
            sources["app.main"] = (
                f"module app.main; {imports} "
                f"let total: Rat={calls}; run total;"
            )

            root = "app.main"
            loaded, module_order = _load_reachable_modules(sources, root)
            symbols = _build_symbols(loaded)
            actual = _build_namespaces(loaded, symbols, module_order)

            oracle_modules, oracle_order = _reachable_asts(sources, root)
            oracle = _visible_namespaces(oracle_modules, oracle_order)
            self.assertEqual(module_order, oracle_order)
            for module_name, visible in oracle.items():
                expected = {
                    spelling: symbols[owner][declaration]
                    for spelling, (owner, declaration) in visible.items()
                }
                self.assertEqual(actual[module_name], expected)

            # Direct-import namespaces do not re-export transitive imports.
            self.assertNotIn("seed", actual[root])
            self.assertIn("seed", actual["lib.m0"])

            certificate = export_resolver_order_certificate(sources, root)
            global_ids = {
                (entry["module"], entry["declaration"]): entry["id"]
                for entry in certificate["name_table"]
                if entry["kind"] == "global"
            }
            records = {record["module"]: record for record in certificate["modules"]}
            for module_name in module_order:
                module = oracle_modules[module_name]
                expected_external = [
                    global_ids[(imported.module_name, declaration.name)]
                    for imported in sorted(
                        module.imports, key=lambda item: item.module_name
                    )
                    for declaration in sorted(
                        oracle_modules[imported.module_name].declarations,
                        key=lambda item: item.name,
                    )
                ]
                self.assertEqual(
                    records[module_name]["external_names"], expected_external
                )

            compiled = compile_sources(sources, root)
            self.assertEqual(
                evaluate_program(compiled),
                sum(range(1, module_count + 1)),
            )
            reversed_sources = dict(reversed(list(sources.items())))
            self.assertEqual(
                certificate,
                export_resolver_order_certificate(reversed_sources, root),
            )

