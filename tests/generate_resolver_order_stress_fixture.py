"""Generate bounded namespace graph certificates for the Lean checker."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from arithion.language import export_resolver_order_certificate


def make_sources(module_count: int) -> dict[str, str]:
    if not 1 <= module_count <= 8:
        raise ValueError("module_count must be between one and eight")

    sources = {
        "base.shared": "module base.shared; let seed: Rat=1;",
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
    calls = "+".join(f"inc{index}(0)" for index in range(module_count))
    sources["app.main"] = (
        f"module app.main; {imports} "
        f"let total: Rat={calls}; run total;"
    )
    return sources


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(
            "usage: generate_resolver_order_stress_fixture.py OUTPUT_PATH"
        )

    certificates = [
        export_resolver_order_certificate(make_sources(count), "app.main")
        for count in range(1, 9)
    ]
    raw = json.dumps(
        certificates,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(raw, encoding="utf-8")
    if output.read_text(encoding="utf-8") != raw:
        raise RuntimeError("namespace stress fixture was not written exactly")


if __name__ == "__main__":
    main()
