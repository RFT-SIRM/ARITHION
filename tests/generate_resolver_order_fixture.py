"""Generate a deterministic multi-module resolver certificate for Lean CI."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from arithion.language import export_resolver_order_certificate
from resolver_order_fixtures import MULTI_MODULE_ROOT, MULTI_MODULE_SOURCES


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: generate_resolver_order_fixture.py OUTPUT_PATH")
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    certificate = export_resolver_order_certificate(
        MULTI_MODULE_SOURCES, MULTI_MODULE_ROOT
    )
    raw = json.dumps(
        certificate,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    output.write_text(raw, encoding="utf-8")
    if output.read_text(encoding="utf-8") != raw:
        raise RuntimeError("resolver certificate fixture was not written exactly")


if __name__ == "__main__":
    main()
