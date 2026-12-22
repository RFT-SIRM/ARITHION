"""Deterministic source-program graphs for Python/Lean semantic stress checks."""

from __future__ import annotations


def make_sources(case_index: int) -> dict[str, str]:
    if not isinstance(case_index, int) or isinstance(case_index, bool):
        raise TypeError("case_index must be an integer")
    if not 0 <= case_index <= 7:
        raise ValueError("case_index must be between zero and seven")

    offset = case_index + 2
    sources = {
        "base.shared": (
            f"module base.shared; let offset: Rat={offset}; "
            "fn add_offset(value: Rat)->Rat=value+offset;"
        )
    }

    for layer in range(case_index):
        if layer == 0:
            body = "let value: Rat=add_offset(value) in value+offset"
            imports = "import base.shared; "
        else:
            body = (
                f"let value: Rat=transform{layer - 1}(value) in value+{layer}"
            )
            imports = f"import lib.layer{layer - 1}; "
        sources[f"lib.layer{layer}"] = (
            f"module lib.layer{layer}; {imports}"
            f"fn transform{layer}(value: Rat)->Rat={body};"
        )

    root_imports = "import base.shared; "
    if case_index:
        root_imports += f"import lib.layer{case_index - 1}; "
        function_name = f"transform{case_index - 1}"
    else:
        function_name = "add_offset"

    argument = case_index + 1
    sources["app.main"] = (
        f"module app.main; {root_imports}"
        f"run (lambda input: Rat => "
        f"let final: Rat={function_name}(input) in "
        f"let final: Rat=final+offset in final)({argument});"
    )

    # This valid but unreachable source must not enter the certificate.
    sources["unused.dead"] = (
        "module unused.dead; let ignored: Rat=999; "
    )
    return sources


def expected_result(case_index: int) -> int:
    offset = case_index + 2
    argument = case_index + 1
    if case_index == 0:
        return argument + 2 * offset
    return argument + 3 * offset + case_index * (case_index - 1) // 2
