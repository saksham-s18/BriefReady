"""Environment-based application settings.

Values are read from environment variables (prefixed ``BRIEFREADY_``) and,
for local development, from an optional ``.env`` file in the backend folder.
Every setting has a safe default, so the app starts with no ``.env`` at all
and without any real API credentials.
"""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BRIEFREADY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "BriefReady API"
    environment: Environment = "development"
    log_level: LogLevel = "INFO"

    # Comma-separated in the environment, e.g. "http://localhost:5173,https://app.example.com".
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    # Provider options:
    #   fixture     offline samples + deterministic rule extractor (no key, default)
    #   gemini      Google AI Studio free tier (needs llm_api_key)
    #   groq        Groq Cloud free tier (needs llm_api_key)
    #   openrouter  OpenRouter free models (needs llm_api_key)
    #   ollama      Local Ollama server (free, no key needed)
    #   openai      OpenAI Responses API (needs llm_api_key)
    llm_provider: Literal["fixture", "openai", "gemini", "groq", "openrouter", "ollama"] = "fixture"
    # Only read for hosted providers. SecretStr keeps it out of reprs and logs.
    llm_api_key: SecretStr | None = None
    # The name Google uses. Read only when llm_provider is gemini and llm_api_key is unset.
    gemini_api_key: SecretStr | None = Field(default=None, validation_alias="GEMINI_API_KEY")
    # Read only when groq is the provider or the backup, and llm_api_key does not apply.
    groq_api_key: SecretStr | None = Field(default=None, validation_alias="GROQ_API_KEY")
    # Asked only when llm_provider fails. It then receives the client's text too, so it must be
    # chosen here: having a key is not enough.
    llm_backup_provider: Literal["gemini", "groq"] | None = None
    # Optional custom base URL override for OpenAI-compatible providers (e.g. Ollama host).
    llm_base_url: str | None = None
    llm_model: str = "gpt-5.4-mini"
    # One analysis may take this long in total, retries included, before the offline extractor
    # takes over. Hosts such as Heroku drop a request after 30 seconds.
    llm_timeout_seconds: float = Field(default=24, gt=0, le=600)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_max_output_tokens: int = Field(default=16_000, ge=500)

    # Answer with the offline extractor when the model fails, instead of an error.
    llm_fallback: bool = True
    # Built frontend to serve from this app, so one container is the whole site.
    static_dir: str | None = None

    max_brief_chars: int = Field(default=20_000, ge=1)
    max_body_bytes: int = Field(default=200_000, ge=1)
    max_concurrent_analyses: int = Field(default=8, ge=1)
    rate_limit_per_minute: int = Field(default=20, ge=1)
    # Addresses of reverse proxies whose X-Forwarded-For header may be believed. "*" means the
    # app is only reachable through the host's proxy: the last hop is then the client.
    trusted_proxies: Annotated[list[str], NoDecode] = Field(default_factory=list)

    session_ttl_minutes: float = Field(default=120, gt=0)
    max_sessions: int = Field(default=500, ge=1)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("trusted_proxies", mode="before")
    @classmethod
    def _split_proxies(cls, value: object) -> object:
        if isinstance(value, str):
            return [address.strip() for address in value.split(",") if address.strip()]
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator(
        "llm_api_key", "gemini_api_key", "groq_api_key", "llm_backup_provider", mode="before"
    )
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached). Override via FastAPI dependency overrides."""
    return Settings()
