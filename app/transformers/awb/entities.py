"""Resolve the undeclared named entities in the AWB XML to Unicode characters.

The AWB XML (TCDH retro-digitization) uses HTML and TCDH-specific entities without
a DTD, so it cannot be parsed as is. HTML entities are resolved via the standard
library, TCDH-specific ones via entity_mapping.csv. The XML built-ins (&amp; &lt;
&gt; &quot; &apos;) are kept.
"""

import csv
import html.entities
import re
from pathlib import Path

MAPPING_PATH = Path(__file__).parent / "entity_mapping.csv"

XML_BUILTIN_ENTITIES = {"amp", "lt", "gt", "quot", "apos"}
ENTITY_PATTERN = re.compile(r"&([A-Za-z][A-Za-z0-9]*);")


def load_mapping(path: Path = MAPPING_PATH) -> dict[str, str]:
    """Read entity_mapping.csv and turn 'U+006F U+036E' into the actual characters."""
    with open(path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        return {
            row["entity"]: "".join(
                chr(int(cp.removeprefix("U+"), 16)) for cp in row["codepoints"].split()
            )
            for row in reader
        }


def replace_entities(text: str, mapping: dict[str, str]) -> tuple[str, set[str]]:
    """Return the text with entities replaced and the set of unknown entity names."""
    unknown = set()

    def resolve(match: re.Match) -> str:
        name = match.group(1)
        if name in XML_BUILTIN_ENTITIES:
            return match.group(0)
        if name in mapping:
            return mapping[name]
        if f"{name};" in html.entities.html5:
            return html.entities.html5[f"{name};"]
        unknown.add(name)
        return match.group(0)

    return ENTITY_PATTERN.sub(resolve, text), unknown
