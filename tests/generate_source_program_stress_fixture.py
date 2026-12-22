"""Generate canonical source-program v1 certificates for a family of module graphs."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from arithion.language import export_source_program_certificate
from source_program_stress import make_closure_sources, make_sources


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(
            "usage: generate_source_program_stress_fixture.py OUTPUT_PATH"
        )

    certificates = [
        export_source_program_certificate(make_sources(case_index), "app.main")
        for case_index in range(8)
    ]
    certificates.extend(
        export_source_program_certificate(
            make_closure_sources(function_name), "app.main"
        )
        for function_name in ("make_outer", "make_shadow")
    )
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
        raise RuntimeError("source-program stress fixture was not written exactly")


if __name__ == "__main__":
    main()
