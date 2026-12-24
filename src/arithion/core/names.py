"""Stable identifiers used by the typed core binding layer."""
from __future__ import annotations
import re
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}\Z", re.ASCII)
def validate_identifier(name: str) -> str:
    """Validate a case-sensitive, ASCII identifier of at most 128 characters."""
    if not isinstance(name, str) or _IDENTIFIER.fullmatch(name) is None:
        raise ValueError("identifier must match [A-Za-z_][A-Za-z0-9_]{0,127}")
    return name
