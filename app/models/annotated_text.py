from typing import Annotated, Literal

from pydantic import Field

from app.models.base import BaseModel
from app.models.source import Source


class BaseAnnotationSpan(BaseModel):
    start: int
    end: int
    text: str


class TextAnnotationSpan(BaseAnnotationSpan):
    type: Literal["text"]
    labels: list[str]


class BibRefAnnotationSpan(BaseAnnotationSpan):
    type: Literal["bibref"]
    bib_id: str
    full_reference: "AnnotatedTextData | None" = None
    bibliography_url: str | None = None


class LinkAnnotationSpan(BaseAnnotationSpan):
    type: Literal["link"]
    target: str


class CrossRefTarget(BaseModel):
    source: Source
    source_id: str | None = None
    lemma: str | None = None
    sense_id: str | None = None


class CrossRefAnnotationSpan(BaseAnnotationSpan):
    type: Literal["crossref"]
    target: CrossRefTarget | None = None
    variant: Literal["arrow"] | None = None
    missing: bool = False


class XmlAttributeSpan(BaseAnnotationSpan):
    type: Literal["xmlattribute"]
    from_tag: str
    from_attribute: str
    value: str


AnnotationSpan = Annotated[
    TextAnnotationSpan
    | BibRefAnnotationSpan
    | CrossRefAnnotationSpan
    | LinkAnnotationSpan
    | XmlAttributeSpan,
    Field(discriminator="type"),
]


class AnnotatedTextData(BaseModel):
    text: str
    annotations: list[AnnotationSpan]
