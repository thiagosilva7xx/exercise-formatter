from __future__ import annotations

import re

REPLACEMENT_CHARACTER = "\ufffd"

XML_INVALID = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def replace_xml_invalid(text: str) -> tuple[str, tuple[int, ...]]:
    offsets = tuple(match.start() for match in XML_INVALID.finditer(text))
    if not offsets:
        return text, ()
    return XML_INVALID.sub(REPLACEMENT_CHARACTER, text), offsets
