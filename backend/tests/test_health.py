from fastapi.testclient import TestClient

from app import __version__


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "BriefReady API",
        "version": __version__,
        "environment": "test",
    }


def test_health_does_not_leak_secrets(clean_env, monkeypatch) -> None:
    from app.core.config import Settings
    from app.main import create_app

    settings = Settings(_env_file=None, llm_api_key="sk-placeholder-not-real")
    with TestClient(create_app(settings)) as client:
        body = client.get("/health").text

    assert "sk-placeholder-not-real" not in body


def test_health_allows_configured_cors_origin(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_health_rejects_unknown_cors_origin(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "https://evil.example.com"})

    assert "access-control-allow-origin" not in response.headers


def test_unknown_route_returns_404(client: TestClient) -> None:
    assert client.get("/does-not-exist").status_code == 404
