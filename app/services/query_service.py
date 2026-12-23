import os
import re
from typing import Optional

from fastapi import HTTPException
from pymongo import MongoClient

from app.models.entry import Entry, EntryList
from app.models.query_summary import QuerySummary

EXCLUDED_FIELDS = {"_id": False, "flatSenses": False}
QUERY_TIMEOUT_MS = 15_000


def build_lemma_query(lemma: str) -> dict:
    if pattern_match := re.match(r"^/([^/]+)/([imxs]*)?$", lemma):
        pattern = pattern_match.group(1)
        flags = pattern_match.group(2) or ""
        return {"headword.lemma": {"$regex": pattern, "$options": flags}}
    else:
        return {
            "$or": [
                {"headword.lemma": lemma},
                {"meta.sourceId": lemma},
                {"lexId": lemma},
            ]
        }


def simple_containment_query(arg_name, db_field_name):
    def containment(args):
        escaped = re.escape(args[arg_name])
        return {db_field_name: {"$regex": escaped, "$options": "i"}}

    return containment


dispatcher = {
    "term": lambda args: {"$text": {"$search": args["term"]}},
    "lemma": lambda args: build_lemma_query(args["lemma"]),
    "resources": lambda args: {
        "meta.source": {"$in": [s.value for s in args["resources"]]}
    },
    "pos": lambda args: {"grammar.pos.value": args["pos"]},
    "npos": lambda args: {"grammar.pos.normalized": args["npos"]},
    "senses": simple_containment_query("senses", "flatSenses.definition.text"),
    "etymology": simple_containment_query("etymology", "etymology.text"),
}


def build_query(**kwargs) -> dict:
    query = {}

    for key, func in dispatcher.items():
        if kwargs.get(key) is not None:
            query = {**query, **func(kwargs)}

    return query


def item_pagination(page: int, results_per_page: int) -> list[dict]:
    return [
        {
            "$facet": {
                "items": [
                    {"$skip": (page - 1) * results_per_page},
                    {"$limit": results_per_page},
                ],
                "total": [{"$count": "count"}],
            }
        },
        {
            "$addFields": {
                "total": {"$ifNull": [{"$first": "$total.count"}, 0]},
                "page": {"$literal": page},
                "itemsPerPage": {"$literal": results_per_page},
            }
        },
    ]


class QueryService:
    def __init__(self):
        self.client = MongoClient(os.environ["MONGODB_URI"])
        self.db = self.client["lex"]
        self.entries = self.db.get_collection("entries")

    def complex_search(
        self,
        term: Optional[str],
        page: int,
        results_per_page: int,
        **filters,
    ) -> EntryList:
        pipeline = [
            {"$match": build_query(term=term, **filters)},
            {"$project": EXCLUDED_FIELDS},
            *item_pagination(page, results_per_page),
        ]

        return next(self.entries.aggregate(pipeline, maxTimeMS=QUERY_TIMEOUT_MS))

    def query_summary(
        self,
        term: Optional[str],
        page: int,
        results_per_page: int,
        **filters,
    ) -> QuerySummary:
        max_senses = 10

        pipeline = [
            {"$match": build_query(term=term, **filters)},
            {"$project": EXCLUDED_FIELDS},
            *(
                []
                if term is None
                else [{"$addFields": {"score": {"$meta": "textScore"}}}]
            ),
            {
                "$facet": {
                    "items": [
                        {
                            "$project": {
                                "headword": 1,
                                "meta": 1,
                                "lexId": 1,
                                "mainSenses": {
                                    "$firstN": {
                                        "input": "$senses.definition.text",
                                        "n": max_senses,
                                    }
                                },
                                "grammar": 1,
                                "score": 1,
                            },
                        },
                        {"$sort": {"score": -1}},
                        {"$unset": "score"},
                        {"$skip": (page - 1) * results_per_page},
                        {"$limit": results_per_page},
                    ],
                    "total": [
                        {
                            "$count": "count",
                        },
                    ],
                    "countsByResource": [
                        {
                            "$group": {
                                "_id": "$meta.source",
                                "count": {"$sum": 1},
                            },
                        },
                        {
                            "$project": {
                                "source": "$_id",
                                "_id": 0,
                                "count": {"$ifNull": ["$count", 0]},
                            }
                        },
                    ],
                }
            },
            {"$addFields": {"total": {"$ifNull": [{"$first": "$total.count"}, 0]}}},
        ]

        return next(self.entries.aggregate(pipeline, maxTimeMS=QUERY_TIMEOUT_MS))

    def fetch_lemma_display(self, lemma_id: str) -> Entry:
        result = self.entries.find_one({"lexId": lemma_id}, projection=EXCLUDED_FIELDS)

        if result is None:
            raise HTTPException(status_code=404, detail=f"Unknown id: {lemma_id!r}")

        return result

    def fetch_keywords(self, letter: str, page: int, results_per_page: int):
        cursor = self.entries.aggregate(
            [
                {"$match": {"indexLetter": letter.upper()}},
                {
                    "$group": {
                        "_id": "$headword.lemma",
                    }
                },
                {"$project": {"lemma": "$_id", "_id": False}},
                {"$sort": {"lemma": 1, "index": 1}},
                *item_pagination(page, results_per_page),
            ],
            collation={"locale": "de"},
            maxTimeMS=QUERY_TIMEOUT_MS,
        )
        return next(cursor)
