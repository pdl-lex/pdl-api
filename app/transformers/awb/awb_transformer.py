# See Readme.md in app/transformers/awb/ for details on the AWB data and transformation approach.

import csv
from pathlib import Path

import lxml.etree as ET  # noqa: N812

from app.transformers.awb.entities import load_mapping, replace_entities
from app.transformers.base_xml_transformer import (
    BaseXmlTransformer,
    TransformationError,
    assign_missing_sense_ids,
    extract_text,
    grammatical_feature,
    xpath,
)

ADDITIONAL_INFO_FIELDS = {
    "Etymologie": './/sense[@ana="verweisblock"]',
    "Formen": './/sense[@ana="formblock"]',
    "Kommentar": './/sense[@ana="kommentarblock"]',
}

gender_map_path = Path(__file__).parent / "gender_mapping.csv"
with open(gender_map_path, newline="", encoding="utf-8") as csvfile:
    reader = csv.DictReader(csvfile)
    GENDER_MAPPING = {row["awb_tag"]: row["normalized"] for row in reader}

pos_map_path = Path(__file__).parent / "pos_mapping.csv"
with open(pos_map_path, newline="", encoding="utf-8") as csvfile:
    reader = csv.DictReader(csvfile)
    POS_MAPPING = {row["awb_tag"]: row["normalized"] for row in reader}

ENTITY_MAPPING = load_mapping()


# --- Sense extraction chain (module-level, matches BDO pattern) ---


def _text_without_orig(node):
    """Return the text of a node, skipping the <orig> part of <choice> so only <reg> remains."""
    return "".join(node.xpath(".//text()[not(ancestor::orig)]"))


def split_sense_text(node):
    """Split a meaning block into the leading definition and the remaining citation text.

    The definition is the run of <hi>/<lb> elements at the start of the block, up to
    the first plain text. The bold sense number (first child) and nested sub-senses
    are skipped; text following a nested sense is kept.
    """
    definition = []
    rest = [node.text or ""]
    in_definition = not (node.text or "").strip()
    is_first = in_definition

    for child in node:
        if child.tag != "sense":
            is_number = is_first and child.tag == "hi" and child.get("rend") == "bold"
            is_first = False
            if in_definition and child.tag in ("hi", "lb"):
                target = definition
            else:
                in_definition = False
                target = rest
            if not is_number:
                target.append(_text_without_orig(child))

        tail = child.tail or ""
        if tail.strip():
            in_definition = False
        (definition if in_definition else rest).append(tail)

    definition_text = " ".join("".join(definition).split()).rstrip(":").strip()
    rest_text = " ".join("".join(rest).split())
    return definition_text, rest_text


def transform_sense(node):
    """Transform a meaning block into a sense dict with definition, citation text, and recursively nested sub-senses."""
    definition, citation = split_sense_text(node)
    return {
        "definition": {"text": definition, "annotations": []},
        "sourceId": node.get("value"),
        "label": node.get("n"),
        "senses": [
            transform_sense(subsense)
            for subsense in node.findall("sense[@ana='bedeutungsblock']")
        ],
        "citations": (
            [{"text": citation, "type": "attested", "annotations": []}]
            if citation
            else []
        ),
    }


# --- Transformer class ---


class AwbXmlTransformer(BaseXmlTransformer):
    def load_tree(self, filepath: Path) -> ET._ElementTree:
        text, unknown = replace_entities(
            filepath.read_text(encoding="utf-8"), ENTITY_MAPPING
        )
        if unknown:
            raise TransformationError(
                f"Unknown entities in {filepath}: {', '.join(sorted(unknown))}; "
                "add them to entity_mapping.csv"
            )
        return ET.ElementTree(ET.fromstring(text.encode("utf-8")))

    # --- @xpath field extractors ---

    @xpath("form[@type='headword']/form[@type='lemma']", default=None)
    def headword(self, node):
        if node is None:
            return {"lemma": "", "index": 0}
        return {
            "lemma": (extract_text(node) or "").strip(),
            "index": 0,  # TODO: Determine homograph index if available in the XML
        }

    @xpath("form[@type='headword']/form[@type='variant']", default=[], multiple=True)
    def variants(self, nodes):
        return [(extract_text(node) or "").strip() for node in nodes]

    @xpath("@xml:id", alias="sourceId")
    def source_id(self, id_):
        return id_

    @xpath("sense[@ana='bedeutungsblock']", default=[], multiple=True)
    def senses(self, senses):
        return [transform_sense(sense) for sense in senses]

    @xpath("form[@type='headword']/form[@type='lemma']/@n")
    def pos(self, value):
        return value

    @xpath("form[@type='headword']/form[@type='lemma']/@n")
    def gender(self, value):
        if value is None:
            return None
        return next((part for part in value.split() if part in GENDER_MAPPING), None)

    # --- Static utilities ---

    @staticmethod
    def _build_source_url(source_id: str | None) -> str | None:
        """Build the AWB online dictionary URL from the article ID."""
        if not source_id:
            return None
        return f"https://awb.saw-leipzig.de/AWB?lemid={source_id}"

    @staticmethod
    def _has_text(node) -> bool:
        text = extract_text(node)
        return text is not None and text.strip() != ""

    @staticmethod
    def _any_has_text(nodes) -> bool:
        return any(AwbXmlTransformer._has_text(n) for n in nodes)

    # --- Private extraction methods (use self.root) ---

    def _detect_additional_info_types(self) -> list[str]:
        """Detect which additional information categories (e.g. etymology) are present in the article."""
        return [
            name
            for name, path in ADDITIONAL_INFO_FIELDS.items()
            if self._any_has_text(self.root.xpath(path))
        ]

    # --- Postprocess ---

    def postprocess(self, data, _element):
        """Enrich the transformed entry with metadata, grammar, and additional info types."""
        data["language"] = "de"
        source_id = data.pop("sourceId")
        data["meta"] = {
            "source": "awb",
            "sourceId": source_id,
            "sourceUrl": self._build_source_url(source_id),
        }
        assign_missing_sense_ids(data.get("senses", []), source_id)
        data["grammar"] = {
            "pos": grammatical_feature(data.pop("pos"), POS_MAPPING),
            "gender": grammatical_feature(data.pop("gender"), GENDER_MAPPING),
            "number": grammatical_feature(None),
        }
        data["additionalInfoTypes"] = self._detect_additional_info_types()

        return data
