import gzip
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pymongo.errors import ExecutionTimeout
from starlette.datastructures import UploadFile

from app.models.entry import Entry, EntryList, KeywordList
from app.models.query_summary import QuerySummary
from app.models.source import Resource, Source
from app.services.import_service import ImportService
from app.services.query_service import QueryService

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


API_KEY = os.environ["API_UPLOAD_KEY"]
MAX_RESULTS_PER_PAGE = 100

Page = Annotated[int, Query(ge=1)]
ResultsPerPage = Annotated[int, Query(ge=1, le=MAX_RESULTS_PER_PAGE)]


def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return x_api_key


@asynccontextmanager
async def lifespan(app: FastAPI):
    query_service = QueryService()
    app.state.query_service = query_service

    import_service = ImportService()
    app.state.import_service = import_service

    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ["ALLOWED_ORIGINS"].split(";"),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/robots.txt", include_in_schema=False, response_class=PlainTextResponse)
def robots_txt() -> str:
    return "User-agent: *\nDisallow: /\n"


@app.exception_handler(ExecutionTimeout)
def handle_query_timeout(request: Request, exc: ExecutionTimeout) -> JSONResponse:
    logger.warning(f"Query timed out: {request.url.path}")
    return JSONResponse(status_code=503, content={"detail": "Query took too long"})


@app.get("/lemma/{lemma_id:path}", tags=["Search"])
def fetch_lemma_display_entry(lemma_id: str = "bwb__Datschi") -> Entry:
    return app.state.query_service.fetch_lemma_display(lemma_id)


@app.get("/search", tags=["Search"])
def complex_search(
    q: Optional[str] = None,
    lemma: Optional[str] = Query(default=None),
    pos: Optional[str] = Query(default=None),
    npos: Optional[str] = Query(default=None),
    resources: Optional[list[Source]] = Query(default=None),
    senses: Optional[str] = None,
    etymology: Optional[str] = None,
    page: Page = 1,
    results_per_page: ResultsPerPage = 10,
) -> EntryList:
    query_service: QueryService = app.state.query_service

    return query_service.complex_search(
        term=q,
        lemma=lemma,
        page=page,
        results_per_page=results_per_page,
        resources=resources,
        pos=pos,
        npos=npos,
        senses=senses,
        etymology=etymology,
    )


@app.get("/summary", tags=["Search"])
def query_summary(
    q: Optional[str] = None,
    lemma: Optional[str] = Query(default=None),
    pos: Optional[str] = Query(default=None),
    npos: Optional[str] = Query(default=None),
    resources: Optional[list[Source]] = Query(default=None),
    senses: Optional[str] = None,
    etymology: Optional[str] = None,
    page: Page = 1,
    results_per_page: ResultsPerPage = 10,
) -> QuerySummary:
    query_service: QueryService = app.state.query_service

    return query_service.query_summary(
        term=q,
        lemma=lemma,
        page=page,
        results_per_page=results_per_page,
        resources=resources,
        pos=pos,
        npos=npos,
        senses=senses,
        etymology=etymology,
    )


@app.post("/upload", include_in_schema=False)
async def upload(
    request: Request, resource: Resource, _api_key: str = Depends(verify_api_key)
):
    # A declared UploadFile parameter would be read before the API key is checked.
    form = await request.form()
    file = form.get("file")
    if not isinstance(file, UploadFile):
        raise HTTPException(status_code=422, detail="Missing file")

    logger.info(f"Starting {resource.value} update")
    import_service: ImportService = app.state.import_service

    content = await file.read()

    logger.info(f"Decompressing data")
    lines = gzip.decompress(content).decode("utf-8").splitlines()

    logger.info(f"Loading data")

    logger.info(f"Inserting entries into db")

    try:
        result = import_service.insert_data(
            (json.loads(line) for line in lines if line.strip()), resource=resource
        )
        logger.info(f"Successfully inserted {result['inserted_count']} documents")
        return {
            "status": "success",
            "inserted_count": result["inserted_count"],
            "message": f"Successfully inserted {result['inserted_count']} documents",
        }
    except Exception as err:
        logger.error(f"Insert operation failed: {str(err)}")
        raise HTTPException(
            status_code=500, detail=f"Insert operation failed: {str(err)}"
        ) from err


@app.get("/keywords/{letter}", tags=["Search"])
def get_by_letter(
    letter: str | None, page: Page = 1, results_per_page: ResultsPerPage = 10
) -> KeywordList:
    query_service: QueryService = app.state.query_service

    return query_service.fetch_keywords(
        letter, page=page, results_per_page=results_per_page
    )
