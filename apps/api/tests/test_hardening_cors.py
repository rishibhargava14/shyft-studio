"""A server error must still carry CORS headers, or the browser shows it as 'Can't reach the server'."""

from fastapi.testclient import TestClient

from app.main import app


def test_500_keeps_cors_headers():
    @app.get("/_boom")
    def boom():
        raise RuntimeError("model blew up")

    client = TestClient(app, raise_server_exceptions=False)
    r = client.get("/_boom", headers={"Origin": "https://rishibhargava14-shyft-web.onrender.com"})
    assert r.status_code == 500
    assert r.headers.get("access-control-allow-origin") == "*"


def test_secret_cleaning(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("GEMINI_API_KEY", '"AQ.abc123\n"')
    assert Settings().gemini_api_key == "AQ.abc123"
