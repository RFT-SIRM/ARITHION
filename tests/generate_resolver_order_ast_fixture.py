"""Generate the bounded all-expression-nodes resolver certificate fixture."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from arithion.language import export_resolver_order_certificate
from resolver_order_ast_fixtures import (
    AST_CORRESPONDENCE_ROOT,
    AST_CORRESPONDENCE_SOURCES,
)


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(
            "usage: generate_resolver_order_ast_fixture.py OUTPUT_PATH"
        )
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    certificate = export_resolver_order_certificate(
        AST_CORRESPONDENCE_SOURCES, AST_CORRESPONDENCE_ROOT
    )
    raw = json.dumps(
        certificate,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    output.write_text(raw, encoding="utf-8")
    if output.read_text(encoding="utf-8") != raw:
        raise RuntimeError("AST correspondence fixture was not written exactly")


if __name__ == "__main__":
    main()
