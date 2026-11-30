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


BDO_RESOURCES = [Resource.BWB, Resource.DIBS, Resource.WBF]


CitationType = Literal["example", "constructed", "attested", "corpus_example"]


class Citation(AnnotatedTextData):
    type_: CitationType = Field(alias="type")


class Sense(BaseModel):
    n: str | None = None
    def_: AnnotatedTextData = Field(alias="def")
    sense: list["Sense"] = []
    cit: list[Citation] = []
    source_id: str | None = Field(alias="sourceId", default=None)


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
    source: Resource
    source_id: str | None = Field(alias="sourceId", default=None)
    source_url: str | None = Field(alias="sourceUrl", default=None)
    original_source: str | None = Field(alias="originalSource", default=None)
    retrieved_at: date | None = Field(alias="retrievedAt", default=None)


class Headword(BaseModel):
    lemma: str
    index: int


class Entry(BaseModel):
    headword: Headword
    grammar: Grammar
    lex_id: str = Field(alias="lexId")
    meta: EntryMeta
    index_letter: str = Field(
        alias="indexLetter", min_length=1, max_length=1, default="#"
    )
    variants: list[str]
    etym: AnnotatedTextData | None = None
    sense: list[Sense] = []
    xml_lang: str = Field(alias="xml:lang")
    family: list[str] = []
    derivations: list[AnnotatedTextData] = []
    compounds: list[AnnotatedTextData] = []
    additional_info_type_available: list[str] = Field(
        alias="additionalInfoTypeAvailable", default=[]
    )
    cit: list[Citation] = []
    media_files: list[MediaFile] = Field(alias="mediaFiles", default=[])


class EntryList(BaseModel):
    items: list[Entry]
    total: int
    page: int
    items_per_page: int = Field(alias="itemsPerPage")


class KeywordListItem(BaseModel):
    lemma: str


class KeywordList(BaseModel):
    items: list[KeywordListItem]
    total: int
    page: int
    items_per_page: int = Field(alias="itemsPerPage")
