"""Regression tests for canonical resolver-order certificates."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

from arithion.language import ResolutionError, export_resolver_order_certificate
import arithion.language.compiler as compiler
import arithion.language.resolver_certificate as resolver_certificate
from resolver_order_fixtures import MULTI_MODULE_ROOT, MULTI_MODULE_SOURCES


def _global_ids(certificate: dict[str, object]) -> dict[tuple[str, str], int]:
    return {
        (entry["module"], entry["declaration"]): entry["id"]
        for entry in certificate["name_table"]
        if entry["kind"] == "global"
    }


def _module_certificate(
    certificate: dict[str, object], module_name: str
) -> dict[str, object]:
    return next(item for item in certificate["modules"] if item["module"] == module_name)


class ResolverOrderCertificateTests(unittest.TestCase):
    def test_certificate_records_exact_local_edges_and_resolver_order(self):
        sources = {
            "numbers.base": "module numbers.base; let seed: Rat=10;",
            "app.main": (
                "module app.main; import numbers.base; "
                "let answer: Rat=left+seed; let left: Rat=seed+1; run answer;"
            ),
        }
        certificate = export_resolver_order_certificate(sources, "app.main")
        ids = _global_ids(certificate)
        app = _module_certificate(certificate, "app.main")
        payload = app["certificate"]

        self.assertEqual(app["imports"], ["numbers.base"])
        self.assertEqual(app["external_names"], [ids[("numbers.base", "seed")]])
        self.assertEqual(
            payload["declared_nodes"],
            [ids[("app.main", "answer")], ids[("app.main", "left")]],
        )
        self.assertEqual(
            payload["dependency_edges"],
            [[ids[("app.main", "left")], ids[("app.main", "answer")]]],
        )
        self.assertEqual(
            [item["name"] for item in payload["ordered_declarations"]],
            [ids[("app.main", "left")], ids[("app.main", "answer")]],
        )
        self.assertEqual(
            [item["type"] for item in app["declarations"]],
            [{"tag": "rat"}, {"tag": "rat"}],
        )
        self.assertEqual([item["declaration"] for item in app["declarations"]], ["answer", "left"])
        self.assertEqual([item["kind"] for item in app["declarations"]], ["value", "value"])

    def test_global_ids_follow_module_and_declaration_names(self):
        sources = {
            "zeta.lib": "module zeta.lib; let z: Rat=1;",
            "alpha.lib": "module alpha.lib; let b: Rat=2; let a: Rat=1;",
            "app.main": (
                "module app.main; import zeta.lib; import alpha.lib; "
                "let local: Rat=a+b+z; run local;"
            ),
        }
        certificate = export_resolver_order_certificate(sources, "app.main")
        globals_in_table = [
            (entry["module"], entry["declaration"], entry["id"])
            for entry in certificate["name_table"]
            if entry["kind"] == "global"
        ]
        self.assertEqual(
            globals_in_table,
            [
                ("alpha.lib", "a", 0),
                ("alpha.lib", "b", 1),
                ("app.main", "local", 2),
                ("zeta.lib", "z", 3),
            ],
        )
        self.assertEqual(
            certificate["name_encoding"],
            "sorted-global-declarations-then-lexical-binder-paths-with-source-spellings-v2",
        )

    def test_certificate_is_stable_under_mapping_and_declaration_reordering(self):
        first = {
            "base.core": "module base.core; let seed: Rat=10;",
            "app.main": (
                "module app.main; import base.core; "
                "let answer: Rat=left+seed; let right: Rat=seed+2; "
                "let left: Rat=seed+1; run answer+right;"
            ),
        }
        second = {
            "app.main": (
                "module app.main; import base.core; "
                "let left: Rat=seed+1; let answer: Rat=left+seed; "
                "let right: Rat=seed+2; run answer+right;"
            ),
            "base.core": "module base.core; let seed: Rat=10;",
        }
        left = export_resolver_order_certificate(first, "app.main")
        right = export_resolver_order_certificate(second, "app.main")
        self.assertEqual(
            json.dumps(left, sort_keys=True, separators=(",", ":")),
            json.dumps(right, sort_keys=True, separators=(",", ":")),
        )

    def test_function_and_local_let_binders_are_unique_and_scoped(self):
        source = (
            "module app.main; let offset: Rat=4; "
            "fn plus(x: Rat)->Rat=let y: Rat=x+offset in y; run plus(2);"
        )
        certificate = export_resolver_order_certificate({"app.main": source}, "app.main")
        ids = _global_ids(certificate)
        app = _module_certificate(certificate, "app.main")
        payload = app["certificate"]

        binders = [
            item for item in certificate["name_table"] if item["kind"] == "binder"
        ]
        all_ids = [item["id"] for item in certificate["name_table"]]
        self.assertEqual(sorted(all_ids), list(range(len(all_ids))))
        self.assertEqual(len(binders), 2)
        self.assertEqual({tuple(item["path"]) for item in binders}, {
            ("function_parameter",),
            ("function_body", "let_name"),
        })
        self.assertEqual(
            payload["dependency_edges"],
            [[ids[("app.main", "offset")], ids[("app.main", "plus")]]],
        )
        plus = next(
            item for item in payload["ordered_declarations"]
            if item["name"] == ids[("app.main", "plus")]
        )
        self.assertEqual(
            plus["type"],
            {
                "tag": "function",
                "domain": {"tag": "rat"},
                "codomain": {"tag": "rat"},
            },
        )
        self.assertEqual(plus["value"]["tag"], "lambda")
        self.assertEqual(plus["value"]["body"]["tag"], "letIn")
        self.assertEqual(
            plus["value"]["body"]["value"]["left"]["name"],
            next(item["id"] for item in binders if item["path"] == ["function_parameter"]),
        )
        self.assertEqual(
            plus["value"]["body"]["body"]["name"],
            next(item["id"] for item in binders if item["path"] == ["function_body", "let_name"]),
        )

    def test_export_uses_nearest_binder_before_imported_name(self):
        sources = {
            "lib.core": "module lib.core; let offset: Rat=100;",
            "app.main": (
                "module app.main; import lib.core; "
                "fn plus(offset: Rat)->Rat="
                "let offset: Rat=offset+1 in offset; run plus(4);"
            ),
        }
        certificate = export_resolver_order_certificate(sources, "app.main")
        ids = _global_ids(certificate)
        app = _module_certificate(certificate, "app.main")
        binders = {
            tuple(item["path"]): item["id"]
            for item in certificate["name_table"]
            if item["kind"] == "binder"
        }
        plus = next(
            item for item in app["declarations"]
            if item["declaration"] == "plus"
        )
        local_let = plus["value"]["body"]
        function_parameter_id = binders[("function_parameter",)]
        local_let_id = binders[("function_body", "let_name")]
        imported_offset_id = ids[("lib.core", "offset")]

        self.assertEqual(local_let["tag"], "letIn")
        self.assertEqual(local_let["value"]["left"]["name"], function_parameter_id)
        self.assertEqual(local_let["value"]["left"]["spelling"], "offset")
        self.assertEqual(local_let["body"]["name"], local_let_id)
        self.assertEqual(local_let["body"]["spelling"], "offset")
        self.assertNotEqual(function_parameter_id, imported_offset_id)
        self.assertNotEqual(local_let_id, imported_offset_id)
        self.assertNotEqual(function_parameter_id, local_let_id)

    def test_nested_lambda_let_shadowing_preserves_each_variable_occurrence_id(self):
        sources = {
            "lib.core": "module lib.core; let globalOffset: Rat=100;",
            "app.main": (
                "module app.main; import lib.core; "
                "fn probe(offset: Rat)->Rat="
                "let offset: Rat=(lambda offset: Rat => offset+globalOffset)(offset) in "
                "(lambda offset: Rat => offset+globalOffset)(offset); "
                "run probe(4);"
            ),
        }
        certificate = export_resolver_order_certificate(sources, "app.main")
        ids = _global_ids(certificate)
        binders = {
            tuple(entry["path"]): entry["id"]
            for entry in certificate["name_table"]
            if entry["kind"] == "binder"
            and entry["module"] == "app.main"
            and entry["declaration"] == "probe"
        }
        app = _module_certificate(certificate, "app.main")
        probe = next(
            item for item in app["declarations"]
            if item["declaration"] == "probe"
        )
        local_let = probe["value"]["body"]
        function_parameter = binders[("function_parameter",)]
        value_lambda_parameter = binders[
            ("function_body", "let_value", "function", "lambda_parameter")
        ]
        local_let_binder = binders[("function_body", "let_name")]
        body_lambda_parameter = binders[
            ("function_body", "let_body", "function", "lambda_parameter")
        ]
        global_offset = ids[("lib.core", "globalOffset")]

        value_lambda_body = local_let["value"]["function"]["body"]
        self.assertEqual(value_lambda_body["tag"], "add")
        self.assertEqual(
            value_lambda_body["left"],
            {"tag": "variable", "name": value_lambda_parameter, "spelling": "offset"},
        )
        self.assertEqual(
            value_lambda_body["right"],
            {"tag": "variable", "name": global_offset, "spelling": "globalOffset"},
        )
        self.assertEqual(
            local_let["value"]["argument"],
            {"tag": "variable", "name": function_parameter, "spelling": "offset"},
        )

        body_lambda_body = local_let["body"]["function"]["body"]
        self.assertEqual(body_lambda_body["tag"], "add")
        self.assertEqual(
            body_lambda_body["left"],
            {"tag": "variable", "name": body_lambda_parameter, "spelling": "offset"},
        )
        self.assertEqual(
            body_lambda_body["right"],
            {"tag": "variable", "name": global_offset, "spelling": "globalOffset"},
        )
        self.assertEqual(
            local_let["body"]["argument"],
            {"tag": "variable", "name": local_let_binder, "spelling": "offset"},
        )

    def test_imports_are_encoded_as_ordered_direct_external_names_only(self):
        sources = {
            "base.core": "module base.core; let base: Rat=4;",
            "middle.core": (
                "module middle.core; import base.core; let middle: Rat=base+1;"
            ),
            "zeta.core": "module zeta.core; let zeta: Rat=2;",
            "alpha.core": (
                "module alpha.core; let omega: Rat=8; let alpha: Rat=3;"
            ),
            "app.main": (
                "module app.main; import zeta.core; import middle.core; "
                "import alpha.core; run alpha+middle+zeta;"
            ),
        }
        certificate = export_resolver_order_certificate(sources, "app.main")
        ids = _global_ids(certificate)
        app = _module_certificate(certificate, "app.main")
        self.assertEqual(
            app["imports"], ["alpha.core", "middle.core", "zeta.core"]
        )
        self.assertEqual(
            app["external_names"],
            [
                ids[("alpha.core", "alpha")],
                ids[("alpha.core", "omega")],
                ids[("middle.core", "middle")],
                ids[("zeta.core", "zeta")],
            ],
        )
        self.assertNotIn(ids[("base.core", "base")], app["external_names"])

    def test_python_namespace_is_exactly_local_and_direct_import_declarations(self):
        modules, module_order = compiler._load_reachable_modules(
            MULTI_MODULE_SOURCES, MULTI_MODULE_ROOT
        )
        symbols = compiler._build_symbols(modules)
        namespaces = compiler._build_namespaces(modules, symbols, module_order)
        certificate = export_resolver_order_certificate(
            MULTI_MODULE_SOURCES, MULTI_MODULE_ROOT
        )
        global_ids = _global_ids(certificate)

        for module_name, module in modules.items():
            expected = {}
            expected_owners = {}
            for imported in sorted(module.imports, key=lambda item: item.module_name):
                imported_name = imported.module_name
                for declaration in sorted(
                    modules[imported_name].declarations, key=lambda item: item.name
                ):
                    self.assertNotIn(declaration.name, expected)
                    expected[declaration.name] = symbols[imported_name][declaration.name]
                    expected_owners[declaration.name] = imported_name
            for declaration in module.declarations:
                self.assertNotIn(declaration.name, expected)
                expected[declaration.name] = symbols[module_name][declaration.name]
                expected_owners[declaration.name] = module_name

            self.assertEqual(namespaces[module_name], expected)
            for spelling, symbol in namespaces[module_name].items():
                owner = expected_owners[spelling]
                self.assertEqual(symbol, symbols[owner][spelling])
                self.assertIn((owner, spelling), global_ids)

        # app.main imports bridge.math, not base.math: no transitive re-export.
        self.assertNotIn("x", namespaces["app.main"])
        self.assertIn("x", namespaces["bridge.math"])
        self.assertEqual(
            namespaces["app.main"]["final"],
            symbols["bridge.math"]["final"],
        )

    def test_python_binder_collector_matches_parsed_ast_sites_and_spellings(self):
        modules, module_order = compiler._load_reachable_modules(
            MULTI_MODULE_SOURCES, MULTI_MODULE_ROOT
        )
        expected = {}
        for module_name in module_order:
            for declaration in modules[module_name].declarations:
                resolver_certificate._collect_declaration_binders(
                    module_name, declaration, expected
                )

        certificate = export_resolver_order_certificate(
            MULTI_MODULE_SOURCES, MULTI_MODULE_ROOT
        )
        actual = {
            (entry["module"], entry["declaration"], tuple(entry["path"])): entry["spelling"]
            for entry in certificate["name_table"]
            if entry["kind"] == "binder"
        }
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), len(expected))

    def test_multi_module_certificate_preserves_imports_and_lexical_binders(self):
        certificate = export_resolver_order_certificate(
            MULTI_MODULE_SOURCES, MULTI_MODULE_ROOT
        )
        ids = _global_ids(certificate)
        modules = {
            item["module"]: item for item in certificate["modules"]
        }

        self.assertEqual(
            certificate["module_order"],
            ["base.math", "bridge.math", "app.main"],
        )
        self.assertEqual(modules["bridge.math"]["imports"], ["base.math"])
        self.assertEqual(
            modules["bridge.math"]["external_names"],
            [ids[("base.math", "twice")], ids[("base.math", "x")]],
        )
        self.assertEqual(modules["app.main"]["imports"], ["bridge.math"])
        bridge_ids = [
            ids[("bridge.math", name)]
            for name in ("closure", "final", "higher", "through")
        ]
        self.assertEqual(modules["app.main"]["external_names"], bridge_ids)
        self.assertNotIn(ids[("base.math", "x")], modules["app.main"]["external_names"])

        binders = [
            item for item in certificate["name_table"] if item["kind"] == "binder"
        ]
        actual_paths = {
            (item["module"], item["declaration"], tuple(item["path"]))
            for item in binders
        }
        self.assertEqual(
            actual_paths,
            {
                ("base.math", "twice", ("function_parameter",)),
                ("bridge.math", "closure", ("lambda_parameter",)),
                ("bridge.math", "higher", ("lambda_parameter",)),
                ("bridge.math", "higher", ("lambda_body", "lambda_parameter")),
                ("bridge.math", "through", ("let_name",)),
            },
        )
        name_table = certificate["name_table"]
        global_entries = [item for item in name_table if item["kind"] == "global"]
        binder_entries = [item for item in name_table if item["kind"] == "binder"]

        global_keys = [
            (item["module"], item["declaration"]) for item in global_entries
        ]
        self.assertEqual(global_keys, sorted(global_keys))
        self.assertEqual(
            [item["id"] for item in global_entries],
            list(range(len(global_entries))),
        )

        binder_keys = [
            (item["module"], item["declaration"], tuple(item["path"]))
            for item in binder_entries
        ]
        self.assertEqual(binder_keys, sorted(binder_keys))
        self.assertEqual(
            [item["id"] for item in binder_entries],
            list(range(len(global_entries), len(name_table))),
        )

        all_ids = [item["id"] for item in name_table]
        self.assertEqual(sorted(all_ids), list(range(len(all_ids))))

        higher = next(
            item for item in modules["bridge.math"]["declarations"]
            if item["declaration"] == "higher"
        )
        inner_body = higher["value"]["body"]["body"]
        higher_binders = {
            tuple(item["path"]): item["id"]
            for item in binders
            if item["module"] == "bridge.math" and item["declaration"] == "higher"
        }
        inner_id = higher_binders[("lambda_body", "lambda_parameter")]
        self.assertEqual(inner_body["tag"], "add")
        self.assertEqual(inner_body["left"], {"tag": "variable", "name": inner_id, "spelling": "x"})
        self.assertEqual(inner_body["right"], {"tag": "variable", "name": inner_id, "spelling": "x"})

        twice = next(
            item for item in modules["base.math"]["declarations"]
            if item["declaration"] == "twice"
        )
        twice_body = twice["value"]["body"]
        twice_binder_id = next(
            item["id"] for item in binders
            if item["module"] == "base.math"
            and item["declaration"] == "twice"
            and item["path"] == ["function_parameter"]
        )
        self.assertNotEqual(twice_binder_id, ids[("base.math", "x")])
        self.assertEqual(
            twice_body["left"],
            {"tag": "variable", "name": twice_binder_id, "spelling": "x"},
        )
        self.assertEqual(
            twice_body["right"],
            {"tag": "variable", "name": twice_binder_id, "spelling": "x"},
        )

        closure = next(
            item for item in modules["bridge.math"]["declarations"]
            if item["declaration"] == "closure"
        )
        closure_body = closure["value"]["body"]
        closure_binder_id = next(
            item["id"] for item in binders
            if item["module"] == "bridge.math"
            and item["declaration"] == "closure"
            and item["path"] == ["lambda_parameter"]
        )
        self.assertEqual(
            closure_body["left"],
            {"tag": "variable", "name": closure_binder_id, "spelling": "y"},
        )
        self.assertEqual(
            closure_body["right"],
            {"tag": "variable", "name": ids[("base.math", "x")], "spelling": "x"},
        )

        through = next(
            item for item in modules["bridge.math"]["declarations"]
            if item["declaration"] == "through"
        )
        through_body = through["value"]["body"]
        self.assertEqual(
            through_body["right"],
            {"tag": "variable", "name": ids[("base.math", "x")], "spelling": "x"},
        )

        bridge_certificate = modules["bridge.math"]["certificate"]
        self.assertEqual(
            bridge_certificate["dependency_edges"],
            [
                [ids[("bridge.math", "closure")], ids[("bridge.math", "final")]],
                [ids[("bridge.math", "through")], ids[("bridge.math", "final")]],
            ],
        )
        self.assertEqual(
            [
                item["declaration"]
                for item in bridge_certificate["ordered_declarations"]
            ],
            ["closure", "higher", "through", "final"],
        )

        reordered_sources = dict(reversed(list(MULTI_MODULE_SOURCES.items())))
        reordered = export_resolver_order_certificate(
            reordered_sources, MULTI_MODULE_ROOT
        )
        self.assertEqual(
            json.dumps(certificate, sort_keys=True, separators=(",", ":")),
            json.dumps(reordered, sort_keys=True, separators=(",", ":")),
        )

    def test_rational_values_are_reduced_and_boolean_types_are_explicit(self):
        source = (
            "module app.main; let ratio: Rat=6/8; "
            "let enabled: Bool=true; run enabled;"
        )
        certificate = export_resolver_order_certificate({"app.main": source}, "app.main")
        ids = _global_ids(certificate)
        declarations = _module_certificate(certificate, "app.main")["declarations"]
        ratio = next(item for item in declarations if item["name"] == ids[("app.main", "ratio")])
        enabled = next(item for item in declarations if item["name"] == ids[("app.main", "enabled")])
        self.assertEqual(ratio["type"], {"tag": "rat"})
        self.assertEqual(ratio["value"], {"tag": "rational", "numerator": "3", "denominator": "4"})
        self.assertEqual(enabled["type"], {"tag": "bool"})
        self.assertEqual(enabled["value"], {"tag": "boolean", "value": True})


    def test_export_matches_canonical_lean_decoder_fixture(self):
        source = (
            "module app.main; let answer: Rat=left+2; "
            "let left: Rat=4; run answer;"
        )
        actual = export_resolver_order_certificate({"app.main": source}, "app.main")
        fixture_path = Path(__file__).parent / "fixtures" / "resolver_order_v2.json"
        raw = fixture_path.read_text(encoding="utf-8")
        expected = json.loads(raw)
        self.assertEqual(actual, expected)
        self.assertEqual(
            raw,
            json.dumps(expected, ensure_ascii=True, sort_keys=True, separators=(",", ":")),
        )

    def test_unresolved_root_run_name_is_rejected(self):
        source = "module app.main; run missing;"
        with self.assertRaises(ResolutionError) as raised:
            export_resolver_order_certificate({"app.main": source}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_UNRESOLVED_NAME")

    def test_declaration_cycle_is_rejected_before_export(self):
        source = (
            "module app.main; let left: Rat=right; "
            "let right: Rat=left; run left;"
        )
        with self.assertRaises(ResolutionError) as raised:
            export_resolver_order_certificate({"app.main": source}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_DECLARATION_CYCLE")


if __name__ == "__main__":
    unittest.main()
