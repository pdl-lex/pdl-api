from datetime import date
from enum import Enum
from typing import Literal

from pydantic import Field

from app.models.annotated_text import AnnotatedTextData
from app.models.base import BaseModel


class Resource(Enum):
    BDO = "bdo"
    BWB = "bwb"
    DIBS = "dibs"
    WBF = "wbf"
    DWDS = "dwds"
    AWB = "awb"


class Source(Enum):
    BWB = "bwb"
    DIBS = "dibs"
    WBF = "wbf"
    DWDS = "dwds"
    AWB = "awb"


BDO_RESOURCES = [Source.BWB, Source.DIBS, Source.WBF]


CitationType = Literal["example", "constructed", "attested", "corpus_example"]


class Citation(AnnotatedTextData):
    type: CitationType


class Sense(BaseModel):
    label: str | None = None
    definition: AnnotatedTextData
    senses: list["Sense"] = []
    citations: list[Citation] = []
    source_id: str | None = None


class MediaFile(BaseModel):
    url: str
    author: str
    title: str
    license: str


class GrammaticalFeature(BaseModel):
    value: str | None = None
    normalized: str | None = None


class Grammar(BaseModel):
    pos: GrammaticalFeature = Field(default_factory=GrammaticalFeature)
    gender: GrammaticalFeature = Field(default_factory=GrammaticalFeature)
    number: GrammaticalFeature = Field(default_factory=GrammaticalFeature)


class EntryMeta(BaseModel):
    source: Source
    source_id: str | None = None
    source_url: str | None = None
    original_source: str | None = None
    retrieved_at: date | None = None


class Headword(BaseModel):
    lemma: str
    index: int


class Entry(BaseModel):
    headword: Headword
    grammar: Grammar
    lex_id: str
    meta: EntryMeta
    index_letter: str = Field(min_length=1, max_length=1, default="#")
    variants: list[str]
    etymology: AnnotatedTextData | None = None
    senses: list[Sense] = []
    language: str
    family: list[str] = []
    derivations: list[AnnotatedTextData] = []
    compounds: list[AnnotatedTextData] = []
    additional_info_types: list[str] = []
    citations: list[Citation] = []
    media_files: list[MediaFile] = []


class EntryList(BaseModel):
    items: list[Entry]
    total: int
    page: int
    items_per_page: int


class KeywordListItem(BaseModel):
    lemma: str


class KeywordList(BaseModel):
    items: list[KeywordListItem]
    total: int
    page: int
    items_per_page: int
