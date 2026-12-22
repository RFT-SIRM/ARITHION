"""Generated source-program certificates and Python runtime correspondence."""

from __future__ import annotations

from fractions import Fraction
import unittest

from arithion.core.environment import Closure

from arithion.language import (
    compile_sources,
    evaluate_program,
    export_resolver_order_certificate,
    export_source_program_certificate,
)
from source_program_stress import expected_result, make_closure_sources, make_sources


class GeneratedSourceProgramStressTests(unittest.TestCase):

    def test_runtime_closures_capture_only_free_bindings(self):
        expected_capture_values = {
            "make_outer": Fraction(7),
            "make_shadow": Fraction(10),
        }
        for function_name, expected_value in expected_capture_values.items():
            sources = make_closure_sources(function_name)
            program = compile_sources(sources, "app.main")
            closure = evaluate_program(program)

            self.assertIsInstance(closure, Closure)
            self.assertEqual(len(closure.captured), 1)
            captured_name, captured_binding = closure.captured[0]
            self.assertEqual(captured_binding.value, expected_value)
            self.assertNotEqual(captured_name, closure.parameter)
            self.assertEqual(
                tuple(name for name, _ in closure.captured),
                tuple(sorted({name for name, _ in closure.captured})),
            )

            certificate = export_source_program_certificate(sources, "app.main")
            self.assertEqual(
                certificate["root_run_type"],
                {
                    "tag": "function",
                    "domain": {"tag": "rat"},
                    "codomain": {"tag": "rat"},
                },
            )
            self.assertEqual(certificate["run_binders"], [])
            self.assertEqual(
                certificate,
                export_source_program_certificate(
                    dict(reversed(list(sources.items()))), "app.main"
                ),
            )

    def test_imported_closures_shadowing_and_run_certificates_agree(self):
        for case_index in range(8):
            sources = make_sources(case_index)
            root = "app.main"

            program = compile_sources(sources, root)
            actual_value = evaluate_program(program)
            self.assertEqual(actual_value, Fraction(expected_result(case_index)))

            certificate = export_source_program_certificate(sources, root)
            resolver = export_resolver_order_certificate(sources, root)
            self.assertEqual(certificate["version"], 1)
            self.assertEqual(
                certificate["program_encoding"],
                "source-program-v1-with-root-run",
            )
            self.assertEqual(certificate["resolver_certificate"], resolver)
            self.assertEqual(certificate["root_run_type"], {"tag": "rat"})
            self.assertEqual(len(certificate["run_binders"]), 3)
            self.assertEqual(
                [entry["id"] for entry in certificate["run_binders"]],
                list(range(
                    len(resolver["name_table"]),
                    len(resolver["name_table"]) + 3,
                )),
            )
            self.assertNotIn(
                "unused.dead",
                resolver["module_order"],
            )

            # The module chain is a closure-capture chain: each layer imports
            # only the previous layer, while the base values remain non-transitive.
            if case_index:
                top = f"lib.layer{case_index - 1}"
                self.assertIn(top, resolver["module_order"])
                top_record = next(
                    item for item in resolver["modules"]
                    if item["module"] == top
                )
                self.assertEqual(
                    top_record["imports"],
                    [f"lib.layer{case_index - 2}"] if case_index > 1
                    else ["base.shared"],
                )

            reversed_sources = dict(reversed(list(sources.items())))
            self.assertEqual(
                certificate,
                export_source_program_certificate(reversed_sources, root),
            )


if __name__ == "__main__":
    unittest.main()
