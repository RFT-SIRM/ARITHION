"""Generate canonical source-program certificate v1 fixtures."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from arithion.language import export_source_program_certificate
from resolver_order_ast_fixtures import (
    AST_CORRESPONDENCE_ROOT,
    AST_CORRESPONDENCE_SOURCES,
)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(
            "usage: generate_source_program_fixture.py VALID_PATH INVALID_PATH"
        )
    certificate = export_source_program_certificate(
        AST_CORRESPONDENCE_SOURCES, AST_CORRESPONDENCE_ROOT
    )
    valid_raw = json.dumps(
        certificate, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    )
    valid_path, invalid_path = map(Path, sys.argv[1:])
    valid_path.parent.mkdir(parents=True, exist_ok=True)
    valid_path.write_text(valid_raw, encoding="utf-8")
    if valid_path.read_text(encoding="utf-8") != valid_raw:
        raise RuntimeError("source-program fixture was not written exactly")

    malformed = json.loads(valid_raw)
    malformed["root_run_type"] = {"tag": "bool"}
    invalid_raw = json.dumps(
        malformed, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    )
    invalid_path.parent.mkdir(parents=True, exist_ok=True)
    invalid_path.write_text(invalid_raw, encoding="utf-8")
    if invalid_path.read_text(encoding="utf-8") != invalid_raw:
        raise RuntimeError("negative source-program fixture was not written exactly")


if __name__ == "__main__":
    main()
