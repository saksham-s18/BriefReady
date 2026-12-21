import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def test_defaults_require_no_env_or_credentials(clean_env: pytest.MonkeyPatch) -> None:
    settings = Settings(_env_file=None)

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.cors_origins == ["http://localhost:5173"]
    assert settings.llm_api_key is None


def test_reads_prefixed_environment_variables(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("BRIEFREADY_ENVIRONMENT", "production")
    clean_env.setenv("BRIEFREADY_LOG_LEVEL", "debug")
    clean_env.setenv(
        "BRIEFREADY_CORS_ORIGINS", " https://app.example.com/ , http://localhost:5173 ,"
    )

    settings = Settings(_env_file=None)

    assert settings.environment == "production"
    assert settings.log_level == "DEBUG"
    assert settings.cors_origins == ["https://app.example.com", "http://localhost:5173"]


def test_rejects_invalid_environment(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("BRIEFREADY_ENVIRONMENT", "staging-ish")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_blank_llm_key_is_treated_as_unset(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("BRIEFREADY_LLM_API_KEY", "   ")

    assert Settings(_env_file=None).llm_api_key is None


def test_llm_key_is_masked_in_repr(clean_env: pytest.MonkeyPatch) -> None:
    settings = Settings(_env_file=None, llm_api_key="sk-placeholder-not-real")

    assert "sk-placeholder-not-real" not in repr(settings)
    assert "sk-placeholder-not-real" not in str(settings.model_dump())
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "sk-placeholder-not-real"


def test_reads_dotenv_file(clean_env: pytest.MonkeyPatch, tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("BRIEFREADY_ENVIRONMENT=test\n", encoding="utf-8")

    assert Settings(_env_file=env_file).environment == "test"


def test_production_hides_interactive_docs(clean_env: pytest.MonkeyPatch) -> None:
    app = create_app(Settings(_env_file=None, environment="production"))
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/health").status_code == 200


def test_development_exposes_interactive_docs(clean_env: pytest.MonkeyPatch) -> None:
    app = create_app(Settings(_env_file=None, environment="development"))
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 200
