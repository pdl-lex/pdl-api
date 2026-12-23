import gzip
import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ExecutionTimeout

API_KEY = "test-key"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("API_UPLOAD_KEY", API_KEY)
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost")

    from app import main

    monkeypatch.setattr(main, "API_KEY", API_KEY)
    main.app.state.query_service = MagicMock()
    main.app.state.import_service = MagicMock()
    return main.app


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.mark.parametrize("path", ["/search", "/summary", "/keywords/a"])
@pytest.mark.parametrize(
    "params",
    [{"results_per_page": 101}, {"results_per_page": 0}, {"page": 0}],
)
def test_rejects_out_of_range_pagination(client, path, params):
    assert client.get(path, params=params).status_code == 422


def test_accepts_maximum_page_size(app, client):
    app.state.query_service.fetch_keywords.return_value = {
        "items": [],
        "total": 0,
        "page": 1,
        "itemsPerPage": 100,
    }

    response = client.get("/keywords/a", params={"results_per_page": 100})

    assert response.status_code == 200


def test_query_timeout_returns_503(app, client):
    app.state.query_service.query_summary.side_effect = ExecutionTimeout("too slow")

    assert client.get("/summary").status_code == 503


@pytest.mark.parametrize(
    ("headers", "status"), [({}, 422), ({"X-API-Key": "wrong"}, 403)]
)
def test_upload_rejects_unauthorized_without_reading_body(
    client, monkeypatch, headers, status
):
    def fail(*args, **kwargs):
        pytest.fail("Request body was read before the API key was checked")

    monkeypatch.setattr("starlette.requests.Request.stream", fail)

    response = client.post(
        "/upload?resource=bdo", files={"file": b"data"}, headers=headers
    )

    assert response.status_code == status


def test_upload_requires_file(client):
    response = client.post("/upload?resource=bdo", headers={"X-API-Key": API_KEY})

    assert response.status_code == 422


def test_upload_passes_entries_to_import_service(app, client):
    entries = [{"lexId": "a"}, {"lexId": "b"}]
    received = []

    def insert_data(data, resource):
        received.extend(data)
        return {"inserted_count": len(received)}

    app.state.import_service.insert_data.side_effect = insert_data
    content = gzip.compress("\n".join(map(json.dumps, entries)).encode())

    response = client.post(
        "/upload?resource=bdo",
        files={"file": ("bdo.jsonl", content)},
        headers={"X-API-Key": API_KEY},
    )

    assert response.json()["inserted_count"] == 2
    assert received == entries
