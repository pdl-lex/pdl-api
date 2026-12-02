from app.models.annotated_text import (
    AnnotatedTextData,
    BibRefAnnotationSpan,
    CrossRefAnnotationSpan,
    CrossRefTarget,
    LinkAnnotationSpan,
    TextAnnotationSpan,
)
from app.transformers.standoff.character_map import CharacterMap, SpanView
from app.transformers.standoff.standoff_transformer import (
    StandoffTransformer,
    basedata,
    character_map_from_xml,
    preprocess,
    register,
    textspan,
)

REF_TYPE_PREFIXES = {
    None: "",
    "Pfeil": "",
    "ohne": "",
    "siehe": "siehe ",
    "siehe-auch": "siehe auch ",
    "vgl.": "vgl. ",
}


def reference(
    target: str, entry_source: str | None, sense_id: str | None = None
) -> CrossRefTarget:
    """Targets are BDO ids (`bwb__Wald`) or, in WBF, plain lemmas."""
    prefix, separator, _ = target.partition("__")
    if separator:
        return CrossRefTarget(source=prefix, source_id=target, sense_id=sense_id)
    return CrossRefTarget(source=entry_source, lemma=target, sense_id=sense_id)


def get_target(span: SpanView, entry_source: str | None) -> CrossRefTarget | None:
    target = span.get("ziel")
    if target is None:
        return None

    match span.get("ziel-typ"):
        case "Lemma" | "intern":
            return reference(target, entry_source)
        case "Bedeutung":
            entry_id = target.rsplit("_", maxsplit=1)[0]
            return reference(entry_id, entry_source, sense_id=target)
        case _:
            return None


class BdoBaseTransformer(StandoffTransformer):
    def __init__(self, cmap: CharacterMap, entry_source: str | None = None):
        self.entry_source = entry_source
        super().__init__(cmap)

    @classmethod
    def load_xml(cls, xml_node) -> "BdoBaseTransformer":
        entry_source = next(iter(xml_node.xpath("ancestor-or-self::artikel/@wb")), None)
        return cls(character_map_from_xml(xml_node), entry_source)

    @preprocess(order=1)
    def insert_crossref_prefixes(self, cmap: CharacterMap) -> CharacterMap:
        for reference in cmap.spans("verweis"):
            attributes = cmap.span_attributes[reference]

            # insert the verweis-typ into the base text
            insertion = REF_TYPE_PREFIXES.get(attributes.get("verweis-typ"), "")
            cmap = cmap.insert(cmap.get_span_range(reference)[0], insertion)

            if attributes.get("ziel-typ") == "Bedeutung":
                lemma_refs = cmap.get_subspans(reference, tag="lemma-referenz")
                if len(lemma_refs) == 0:
                    continue

                lemma_ref = lemma_refs[0]
                full_lemma = cmap.span_attributes[lemma_ref].get("vollform")

                if full_lemma is None:
                    continue

                homograph_index = self._extract_homograph_index(cmap, lemma_ref)
                cmap.set_text(lemma_ref, full_lemma + homograph_index + ", ")

                if homograph_index:
                    start = cmap.get_span_range(lemma_ref)[0] + len(full_lemma)
                    cmap.add_span("hoch", start, start + len(homograph_index))

                # insert "Bed. " text
                cmap = cmap.insert(
                    cmap.get_span_range(lemma_ref)[1], "Bed. ", reference
                )

        return cmap

    @staticmethod
    def _extract_homograph_index(cmap: CharacterMap, lemma_ref: str) -> str:
        superscripts = cmap.get_subspans(lemma_ref, tag="hoch")
        if len(superscripts) == 0:
            return ""

        start, end = cmap.get_span_range(superscripts[0])
        return cmap.text[start:end].strip()

    @register("lemma-form")
    def serialize_mention(self, span: SpanView) -> TextAnnotationSpan:
        return TextAnnotationSpan(**textspan(span), labels=["italic"])

    @register("hoch")
    def serialize_superscript(self, span: SpanView) -> TextAnnotationSpan:
        return TextAnnotationSpan(**textspan(span), labels=["superscript"])

    @register("beleg-text")
    def serialize_example(self, span: SpanView) -> TextAnnotationSpan:
        return TextAnnotationSpan(**textspan(span), labels=["italic"])

    @register("verweis")
    def serialize_reference(
        self, span: SpanView
    ) -> CrossRefAnnotationSpan | LinkAnnotationSpan:
        if (external := span.get("ziel-extern")) is not None:
            return LinkAnnotationSpan(**basedata(span, "link"), target=external)

        return CrossRefAnnotationSpan(
            **basedata(span, "crossref"),
            variant="arrow" if span.get("verweis-typ") == "Pfeil" else None,
            target=get_target(span, self.entry_source),
            missing=span.get("fehlt") == "ja",
        )

    @register("kompositum")
    def serialize_compound(
        self, span: SpanView
    ) -> CrossRefAnnotationSpan | LinkAnnotationSpan:
        """Kompositum-nodes share the structure of verweis-nodes"""
        return self.serialize_reference(span)


class BdoLiteratureTransformer(StandoffTransformer):
    def get_bibliography_details(self, bib_id: str) -> CharacterMap | None:
        return getattr(self, "_bibliography", {}).get(bib_id)

    @preprocess(order=1)
    def insert_literature_prefixes(self, cmap: CharacterMap) -> CharacterMap:
        for span_id in cmap.spans("literatur-quelle"):
            source_type = cmap.span_attributes[span_id].get("quelle-art")

            if source_type is not None:
                start, _ = cmap.get_span_range(span_id)
                cmap = cmap.insert(start, source_type + " ")

        return cmap

    @preprocess(order=3)
    def add_bib_id_column(self, cmap: CharacterMap) -> CharacterMap:
        for span_id in cmap.spans("literatur-quelle"):
            for subspan in cmap.get_subspans(span_id):
                if subspan not in cmap.span_attributes:
                    cmap.span_attributes[subspan] = {}
                cmap.span_attributes[subspan]["bib_id"] = span_id

        return cmap

    @preprocess(order=4)
    def extract_embedded_bibliography(self, cmap: CharacterMap) -> CharacterMap:
        self._bibliography = {}

        for span_id in cmap.spans("details"):
            bib_id = cmap.span_attributes[span_id].get("bib_id")
            self._bibliography[bib_id] = cmap.pop_span(span_id)

        return cmap

    @register("literatur-quelle")
    def serialize_bibref(self, span: SpanView) -> BibRefAnnotationSpan:
        details = self.get_bibliography_details(span.span_id)
        full_reference = (
            None
            if details is None
            else AnnotatedTextData(
                **BdoBaseTransformer(
                    details, getattr(self, "entry_source", None)
                ).serialize()
            )
        )

        return BibRefAnnotationSpan(
            **basedata(span, "bibref"),
            bibId=span.get("literatur", ""),
            fullReference=full_reference,
        )


class BdoMixedContentTransformer(BdoBaseTransformer, BdoLiteratureTransformer):
    pass
