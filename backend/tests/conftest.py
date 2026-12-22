from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove any BRIEFREADY_* variables from the real environment for isolation."""
    import os

    for key in list(os.environ):
        if key.startswith("BRIEFREADY_") or key in ("GEMINI_API_KEY", "GROQ_API_KEY"):
            monkeypatch.delenv(key, raising=False)
    return monkeypatch


@pytest.fixture
def test_settings(clean_env: pytest.MonkeyPatch) -> Settings:
    # _env_file=None: never read a developer's local .env during tests.
    return Settings(_env_file=None, environment="test")


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(test_settings)) as test_client:
        yield test_client
