from app.models.base import BaseModel
from app.models.entry import EntryMeta, Grammar, Headword, Resource


class LemmaInfo(BaseModel):
    headword: Headword
    grammar: Grammar
    lex_id: str
    meta: EntryMeta
    main_senses: list[str] = []


class ResourceCount(BaseModel):
    source: Resource
    count: int


class QuerySummary(BaseModel):
    total: int
    counts_by_resource: list[ResourceCount]
    items: list[LemmaInfo] = []
