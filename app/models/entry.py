from datetime import date
from enum import Enum
from typing import Optional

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


class Citation(AnnotatedTextData):
    type_: str = Field(alias="type")


class Sense(BaseModel):
    n: Optional[str] = None
    def_: Optional[AnnotatedTextData] = Field(alias="def", default=None)
    sense: list["Sense"] = []
    cit: Optional[list[Citation]] = []
    source_id: Optional[str] = Field(alias="sourceId", default=None)


class MediaFile(BaseModel):
    url: str
    author: str
    title: str
    license: str


class GrammaticalFeatures:
    gender: Optional[str] = None
    pos: Optional[str] = None
    number: Optional[str] = None
    normalized_pos: Optional[str] = Field(alias="nPos", default=None)
    normalized_gender: Optional[str] = Field(alias="nGender", default=None)


class Headword(BaseModel):
    lemma: str
    index: int


class Entry(BaseModel, GrammaticalFeatures):
    headword: Headword
    lex_id: str = Field(alias="lexId")
    retrieved_at: Optional[date] | None = Field(alias="retrievedAt", default=None)
    source_id: Optional[str] = Field(alias="sourceId", default=None)
    source: Resource
    original_source: Optional[str] = Field(alias="originalSource", default=None)
    source_url: Optional[str] = Field(alias="sourceUrl", default=None)
    index_letter: str = Field(
        alias="indexLetter", min_length=1, max_length=1, default="#"
    )
    variants: list[str]
    flat_senses: Optional[list[Sense]] = Field(alias="flatSenses", default=[])
    etym: Optional[AnnotatedTextData] = None
    sense: Optional[list[Sense]] = []
    xml_lang: str = Field(alias="xml:lang")
    family: list[str] | None = None
    derivations: list[AnnotatedTextData] | None = []
    compounds: list[AnnotatedTextData] | None = []
    additional_info_type_available: Optional[list[str]] = Field(
        alias="additionalInfoTypeAvailable", default=[]
    )
    cit: Optional[list[Citation]] = []
    media_files: Optional[list[MediaFile]] = Field(alias="mediaFiles", default=[])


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
