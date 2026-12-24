"""Module resolver and source-to-core elaboration regression tests."""

from fractions import Fraction
import unittest

from arithion.core import RAT, BOOL
from arithion.language import (
    CompiledProgram, ElaborationError, ResolutionError,
    compile_sources, evaluate_program,
)


class ModuleResolutionTests(unittest.TestCase):
    def test_imported_function_value_and_execution(self):
        sources = {
            "math.core": "module math.core; fn twice(x: Rat) -> Rat = x+x;",
            "app.main": "module app.main; import math.core; let answer: Rat=twice(21); run answer;",
        }
        program = compile_sources(sources, "app.main")
        self.assertEqual(program.module_order, ("math.core", "app.main"))
        self.assertEqual(program.result_type, RAT)
        self.assertEqual(evaluate_program(program), Fraction(42))

    def test_forward_declarations_are_topologically_sorted(self):
        source = "module app.main; let answer: Rat=twice(10); fn twice(x: Rat)->Rat=x+x; run answer;"
        self.assertEqual(evaluate_program(compile_sources({"app.main": source}, "app.main")), Fraction(20))

    def test_diamond_module_and_declaration_dependencies_are_ordered(self):
        sources = {
            "common.base": "module common.base; let seed: Rat=10;",
            "left.math": (
                "module left.math; import common.base; "
                "let left: Rat=right+seed; let right: Rat=seed+1;"
            ),
            "right.math": (
                "module right.math; import common.base; "
                "let result: Rat=seed*2;"
            ),
            "app.main": (
                "module app.main; import right.math; import left.math; "
                "run left+result;"
            ),
        }
        program = compile_sources(sources, "app.main")
        self.assertEqual(
            program.module_order,
            ("common.base", "left.math", "right.math", "app.main"),
        )
        self.assertEqual(evaluate_program(program), Fraction(41))

    def test_declaration_order_is_independent_of_source_order(self):
        declarations = (
            "let answer: Rat=left+right; "
            "let right: Rat=seed+2; "
            "let seed: Rat=10; "
            "let left: Rat=seed+1; "
        )
        reordered = (
            "let seed: Rat=10; "
            "let left: Rat=seed+1; "
            "let answer: Rat=left+right; "
            "let right: Rat=seed+2; "
        )
        first = compile_sources(
            {"app.main": "module app.main; " + declarations + "run answer;"},
            "app.main",
        )
        second = compile_sources(
            {"app.main": "module app.main; " + reordered + "run answer;"},
            "app.main",
        )
        self.assertEqual(first.term, second.term)
        self.assertEqual(evaluate_program(first), Fraction(23))
        self.assertEqual(evaluate_program(second), Fraction(23))

    def test_direct_imports_do_not_reexport_transitively(self):
        sources = {
            "base.core": "module base.core; let base: Rat=4;",
            "middle.core": "module middle.core; import base.core; let result: Rat=base+1;",
            "app.main": "module app.main; import middle.core; run result;",
        }
        self.assertEqual(evaluate_program(compile_sources(sources, "app.main")), Fraction(5))
        sources["app.main"] = "module app.main; import middle.core; run base;"
        with self.assertRaises(ResolutionError) as raised:
            compile_sources(sources, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_UNRESOLVED_NAME")

    def test_missing_module_is_rejected(self):
        with self.assertRaises(ResolutionError) as raised:
            compile_sources({"app.main": "module app.main; import missing.core; run 1;"}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_MODULE_NOT_FOUND")

    def test_import_cycle_reports_cycle_path(self):
        sources = {
            "a.core": "module a.core; import b.core; run 1;",
            "b.core": "module b.core; import a.core;",
        }
        with self.assertRaises(ResolutionError) as raised:
            compile_sources(sources, "a.core")
        self.assertEqual(raised.exception.diagnostic.code, "E_IMPORT_CYCLE")
        self.assertIn("a.core -> b.core -> a.core", raised.exception.diagnostic.message)

    def test_duplicate_import_has_previous_span(self):
        sources = {
            "app.main": "module app.main; import lib.core; import lib.core; run 1;",
            "lib.core": "module lib.core; let x: Rat=1;",
        }
        with self.assertRaises(ResolutionError) as raised:
            compile_sources(sources, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_DUPLICATE_IMPORT")
        self.assertIsNotNone(raised.exception.diagnostic.previous_span)

    def test_imported_module_cannot_have_run(self):
        sources = {
            "app.main": "module app.main; import lib.core; run 1;",
            "lib.core": "module lib.core; let x: Rat=1; run x;",
        }
        with self.assertRaises(ElaborationError) as raised:
            compile_sources(sources, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_IMPORTED_MODULE_RUN")

    def test_ambiguous_imported_names_are_rejected(self):
        sources = {
            "left.core": "module left.core; let shared: Rat=1;",
            "right.core": "module right.core; let shared: Rat=2;",
            "app.main": "module app.main; import left.core; import right.core; run 0;",
        }
        with self.assertRaises(ResolutionError) as raised:
            compile_sources(sources, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_AMBIGUOUS_IMPORT")

    def test_local_top_level_declaration_cannot_shadow_import(self):
        sources = {
            "lib.core": "module lib.core; let shared: Rat=1;",
            "app.main": "module app.main; import lib.core; let shared: Rat=2; run shared;",
        }
        with self.assertRaises(ResolutionError) as raised:
            compile_sources(sources, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_IMPORT_SHADOWING")

    def test_top_level_declaration_cycle_is_rejected(self):
        source = "module app.main; let left: Rat=right; let right: Rat=left; run left;"
        with self.assertRaises(ResolutionError) as raised:
            compile_sources({"app.main": source}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_DECLARATION_CYCLE")

    def test_unresolved_name_span_is_exact(self):
        source = "module app.main; run absent;"
        with self.assertRaises(ResolutionError) as raised:
            compile_sources({"app.main": source}, "app.main")
        span = raised.exception.diagnostic.span
        self.assertEqual(source[span.start:span.end], "absent")

    def test_module_header_must_match_mapping_key(self):
        with self.assertRaises(ResolutionError) as raised:
            compile_sources({"app.main": "module other.main; run 1;"}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_MODULE_NAME_MISMATCH")

    def test_invalid_root_path_is_rejected(self):
        with self.assertRaises(ValueError):
            compile_sources({"app.main": "module app.main; run 1;"}, "app..main")

    def test_source_mapping_type_and_entry_bound(self):
        with self.assertRaises(TypeError):
            compile_sources([("app.main", "module app.main; run 1;")], "app.main")
        sources = {f"lib.m{i}": "" for i in range(4096)}
        sources["app.main"] = "module app.main; run 1;"
        with self.assertRaises(ValueError):
            compile_sources(sources, "app.main")

    def test_reachable_module_limit_is_enforced(self):
        imports = "".join(f"import lib.m{i};" for i in range(128))
        sources = {"app.main": f"module app.main; {imports} run 1;"}
        sources.update({f"lib.m{i}": f"module lib.m{i};" for i in range(128)})
        with self.assertRaises(ResolutionError) as raised:
            compile_sources(sources, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_MODULE_LIMIT")

    def test_declaration_limit_is_enforced(self):
        declarations = "".join(f"let value{i}: Rat={i};" for i in range(257))
        source = f"module app.main; {declarations} run value0;"
        with self.assertRaises(ResolutionError) as raised:
            compile_sources({"app.main": source}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_DECLARATION_LIMIT")

    def test_unreachable_source_is_not_parsed(self):
        sources = {
            "app.main": "module app.main; run 3;",
            "unused.lib": "this is not valid source",
        }
        self.assertEqual(evaluate_program(compile_sources(sources, "app.main")), Fraction(3))

    def test_module_order_is_independent_of_import_order(self):
        sources = {
            "left.core": "module left.core; let left: Rat=1;",
            "right.core": "module right.core; let right: Rat=2;",
            "app.main": "module app.main; import right.core; import left.core; run left+right;",
        }
        program = compile_sources(sources, "app.main")
        self.assertEqual(program.module_order, ("left.core", "right.core", "app.main"))
        self.assertEqual(evaluate_program(program), Fraction(3))


class ElaborationTests(unittest.TestCase):
    def test_value_annotation_mismatch_is_rejected(self):
        with self.assertRaises(ElaborationError) as raised:
            compile_sources({"app.main": "module app.main; let value: Bool=1; run value;"}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_DECLARATION_TYPE_MISMATCH")

    def test_function_result_annotation_mismatch_is_rejected(self):
        with self.assertRaises(ElaborationError) as raised:
            compile_sources({"app.main": "module app.main; fn f(x: Rat)->Bool=x+1; run f(2);"}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_DECLARATION_TYPE_MISMATCH")

    def test_local_let_annotation_mismatch_is_rejected(self):
        with self.assertRaises(ElaborationError) as raised:
            compile_sources({"app.main": "module app.main; run let value: Bool=1 in true;"}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_LOCAL_ANNOTATION_MISMATCH")

    def test_nested_function_and_local_let_execute(self):
        source = (
            "module app.main; let apply: Fn(Fn(Rat,Rat),Rat)="
            "lambda f: Fn(Rat,Rat) => f(3); "
            "run apply(lambda x: Rat => let y: Rat=x+4 in y);"
        )
        self.assertEqual(evaluate_program(compile_sources({"app.main": source}, "app.main")), Fraction(7))

    def test_missing_root_run_is_rejected(self):
        with self.assertRaises(ElaborationError) as raised:
            compile_sources({"app.main": "module app.main; let value: Rat=1;"}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_MISSING_RUN")

    def test_internal_names_are_stable_and_collision_free(self):
        sources = {
            "lib.core": "module lib.core; let value: Rat=7;",
            "app.main": "module app.main; import lib.core; let _arithion_user: Rat=9; run value;",
        }
        first = compile_sources(sources, "app.main")
        second = compile_sources(dict(reversed(list(sources.items()))), "app.main")
        self.assertEqual(first.module_order, second.module_order)
        self.assertEqual(first.term, second.term)
        self.assertEqual(evaluate_program(first), Fraction(7))

    def test_compiled_program_type_is_checked_before_execution(self):
        program = compile_sources({"app.main": "module app.main; run 5;"}, "app.main")
        self.assertIsInstance(program, CompiledProgram)
        self.assertEqual(program.result_type, RAT)
        with self.assertRaises(TypeError):
            evaluate_program(object())

    def test_compiled_program_rejects_a_forged_result_type(self):
        program = compile_sources({"app.main": "module app.main; run 5;"}, "app.main")
        forged = CompiledProgram(program.root_module, program.module_order, program.term, BOOL)
        with self.assertRaises(TypeError):
            evaluate_program(forged)

    def test_lambda_parameter_shadows_imported_name(self):
        sources = {
            "lib.core": "module lib.core; let offset: Rat=100;",
            "app.main": "module app.main; import lib.core; fn plus(offset: Rat)->Rat=offset+1; run plus(4);",
        }
        self.assertEqual(evaluate_program(compile_sources(sources, "app.main")), Fraction(5))

    def test_local_let_shadows_imported_name(self):
        sources = {
            "lib.core": "module lib.core; let amount: Rat=100;",
            "app.main": "module app.main; import lib.core; run let amount: Rat=7 in amount+1;",
        }
        self.assertEqual(evaluate_program(compile_sources(sources, "app.main")), Fraction(8))

    def test_imported_value_is_captured_by_imported_function(self):
        sources = {
            "math.core": "module math.core; let offset: Rat=10; fn add_offset(x: Rat)->Rat=offset+x;",
            "app.main": "module app.main; import math.core; run add_offset(2);",
        }
        self.assertEqual(evaluate_program(compile_sources(sources, "app.main")), Fraction(12))

    def test_recursive_function_self_reference_is_rejected(self):
        source = "module app.main; fn recurse(x: Rat)->Rat=recurse(x); run recurse(1);"
        with self.assertRaises(ResolutionError) as raised:
            compile_sources({"app.main": source}, "app.main")
        self.assertEqual(raised.exception.diagnostic.code, "E_DECLARATION_CYCLE")

    def test_boolean_root_expression_is_checked(self):
        program = compile_sources({"app.main": "module app.main; run 2==2;"}, "app.main")
        self.assertEqual(program.result_type, BOOL)
        self.assertIs(evaluate_program(program), True)


if __name__ == "__main__":
    unittest.main()
