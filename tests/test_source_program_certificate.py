"""Source-program certificate v1 export regressions."""

from __future__ import annotations

import unittest

from arithion.language import (
    ElaborationError,
    export_resolver_order_certificate,
    export_source_program_certificate,
)
from resolver_order_ast_fixtures import (
    AST_CORRESPONDENCE_ROOT,
    AST_CORRESPONDENCE_SOURCES,
)


class SourceProgramCertificateTests(unittest.TestCase):
    def test_program_certificate_embeds_unchanged_v2_and_typed_root_run(self):
        program = export_source_program_certificate(
            AST_CORRESPONDENCE_SOURCES, AST_CORRESPONDENCE_ROOT
        )
        resolver = export_resolver_order_certificate(
            AST_CORRESPONDENCE_SOURCES, AST_CORRESPONDENCE_ROOT
        )
        self.assertEqual(program["version"], 1)
        self.assertEqual(
            program["program_encoding"], "source-program-v1-with-root-run"
        )
        self.assertEqual(program["resolver_certificate"], resolver)
        self.assertEqual(program["root_run_type"], {"tag": "rat"})
        self.assertEqual(program["root_run"]["tag"], "apply")
        self.assertEqual(
            [entry["id"] for entry in program["run_binders"]],
            list(range(len(resolver["name_table"]),
                        len(resolver["name_table"]) + 2)),
        )
        self.assertEqual(
            [entry["path"] for entry in program["run_binders"]],
            [
                ["function", "lambda_body", "let_name"],
                ["function", "lambda_parameter"],
            ],
        )
        self.assertEqual(
            [entry["spelling"] for entry in program["run_binders"]],
            ["final", "result"],
        )

    def test_program_export_requires_a_well_typed_root_run(self):
        sources = {"app.main": "module app.main; let value: Rat=1;"}
        with self.assertRaises(ElaborationError):
            export_source_program_certificate(sources, "app.main")

        ill_typed = {
            "app.main": "module app.main; let value: Rat=1; run value==true;"
        }
        with self.assertRaises(ElaborationError):
            export_source_program_certificate(ill_typed, "app.main")


if __name__ == "__main__":
    unittest.main()
