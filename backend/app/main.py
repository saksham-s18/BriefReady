"""FastAPI application factory and ASGI entry point (``app.main:app``)."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import SecretStr

from app import __version__
from app.api.errors import install_error_handlers
from app.api.middleware import (
    BodyLimitMiddleware,
    RateLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.api.routes import analyses, health
from app.core.config import Settings, get_settings
from app.services.analyses import AnalysisService
from app.services.llm.base import ExtractionProvider, ProviderError
from app.services.llm.compatible_provider import PROVIDER_DEFAULTS, CompatibleProvider
from app.services.llm.fallback import FallbackProvider
from app.services.llm.fixture import FixtureProvider
from app.services.llm.openai_provider import OpenAIProvider
from app.services.sessions import SessionStore


def _named_key(settings: Settings, source: str) -> SecretStr | None:
    return {"gemini": settings.gemini_api_key, "groq": settings.groq_api_key}.get(source)


def build_provider(settings: Settings) -> ExtractionProvider | None:
    """The configured provider, or None when a hosted mode has no API key."""
    if settings.llm_provider == "fixture":
        return FixtureProvider()
    if settings.llm_provider == "openai":
        if settings.llm_api_key is None:
            return None
        return OpenAIProvider.create(
            api_key=settings.llm_api_key.get_secret_value(),
            model=settings.llm_model,
            timeout=settings.llm_timeout_seconds,
            retries=settings.llm_max_retries,
            max_output_tokens=settings.llm_max_output_tokens,
        )
    default_base_url, default_model = PROVIDER_DEFAULTS[settings.llm_provider]
    secret = settings.llm_api_key or _named_key(settings, settings.llm_provider)
    if secret is None and settings.llm_provider != "ollama":
        return None
    api_key = secret.get_secret_value() if secret is not None else "ollama"
    model = (
        settings.llm_model
        if "llm_model" in settings.model_fields_set and settings.llm_model.strip()
        else default_model
    )
    base_url = (settings.llm_base_url or "").strip() or default_base_url
    return CompatibleProvider.create(
        source=settings.llm_provider,
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout=settings.llm_timeout_seconds,
        retries=settings.llm_max_retries,
        max_output_tokens=settings.llm_max_output_tokens,
    )


def build_providers(settings: Settings) -> list[ExtractionProvider]:
    """The configured provider, then its backup if one is chosen and has its own key.

    They split the time limit. The first gets one attempt, since asking another company beats
    asking the same one again.
    """
    source = settings.llm_backup_provider
    secret = _named_key(settings, source) if source else None
    if source is None or secret is None or source == settings.llm_provider:
        primary = build_provider(settings)
        return [primary] if primary else []
    half = settings.llm_timeout_seconds / 2
    primary = build_provider(
        settings.model_copy(update={"llm_timeout_seconds": half, "llm_max_retries": 0})
    )
    if primary is None or settings.llm_provider == "fixture":
        return [primary] if primary else []
    base_url, model = PROVIDER_DEFAULTS[source]
    backup = CompatibleProvider.create(
        source=source,
        api_key=secret.get_secret_value(),
        base_url=base_url,
        model=model,
        timeout=half,
        retries=settings.llm_max_retries,
        max_output_tokens=settings.llm_max_output_tokens,
    )
    return [primary, backup]


def create_app(
    settings: Settings | None = None, provider: ExtractionProvider | None = None
) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        # Interactive docs are handy locally but not exposed in production.
        docs_url=None if settings.environment == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.environment == "production" else "/openapi.json",
    )

    if provider is None:
        providers = build_providers(settings)
        provider = providers[0] if providers else None
        if provider and settings.llm_fallback and settings.llm_provider != "fixture":
            provider = FallbackProvider(*providers)

    def get_provider() -> ExtractionProvider:
        if provider is None:
            raise ProviderError(
                "provider_not_configured", "Analysis is not configured on this server.", 503
            )
        return provider

    app.state.analyses = AnalysisService(
        provider=get_provider,
        store=SessionStore(settings.session_ttl_minutes * 60, settings.max_sessions),
        max_concurrent=settings.max_concurrent_analyses,
    )
    install_error_handlers(app)

    # The last one added runs first, so every error response still gets CORS headers.
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_body_bytes)
    app.add_middleware(
        RateLimitMiddleware,
        per_minute=settings.rate_limit_per_minute,
        trusted_proxies=settings.trusted_proxies,
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )

    # Make every `Depends(get_settings)` resolve to the settings this app was built with.
    app.dependency_overrides[get_settings] = lambda: settings

    app.include_router(health.router)
    app.include_router(analyses.router)
    if settings.static_dir:
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="frontend")
    return app


app = create_app()
