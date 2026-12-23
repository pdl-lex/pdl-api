from fastapi.testclient import TestClient


def test_robots_txt_disallows_all_crawlers(monkeypatch):
    monkeypatch.setenv("API_UPLOAD_KEY", "test-key")
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost")

    from app.main import app

    response = TestClient(app).get("/robots.txt")

    assert response.headers["content-type"].startswith("text/plain")
    assert response.text == "User-agent: *\nDisallow: /\n"
