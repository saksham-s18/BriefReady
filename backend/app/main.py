"""FastAPI application factory and ASGI entry point (``app.main:app``)."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.errors import install_error_handlers
from app.api.middleware import (
    BodyLimitMiddleware,
    RateLimitMiddleware,
    RequestContextMiddleware,
)
from app.api.routes import analyses, health
from app.core.config import Settings, get_settings
from app.services.analyses import AnalysisService
from app.services.llm.base import ExtractionProvider, ProviderError
from app.services.llm.fixture import FixtureProvider
from app.services.llm.openai_provider import OpenAIProvider
from app.services.sessions import SessionStore


def build_provider(settings: Settings) -> ExtractionProvider | None:
    """The configured provider, or None when OpenAI mode has no key."""
    if settings.llm_provider == "fixture":
        return FixtureProvider()
    if settings.llm_api_key is None:
        return None
    return OpenAIProvider.create(
        api_key=settings.llm_api_key.get_secret_value(),
        model=settings.llm_model,
        timeout=settings.llm_timeout_seconds,
        retries=settings.llm_max_retries,
        max_output_tokens=settings.llm_max_output_tokens,
    )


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

    provider = provider or build_provider(settings)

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
    return app


app = create_app()
