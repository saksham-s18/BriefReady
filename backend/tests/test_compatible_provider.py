"""Tests for the OpenAI-compatible free LLM provider adapter (Gemini, Groq, OpenRouter, Ollama)."""

import json

import httpx2
import openai
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import build_provider, create_app
from app.services.llm.base import ProviderError
from app.services.llm.compatible_provider import PROVIDER_DEFAULTS, CompatibleProvider
from app.services.llm.fixture import FixtureProvider

GOOD = {
    "title": "Contact form",
    "description": "A contact form.",
    "kind": "feature",
    "evidence_quotes": ["We need a contact form."],
    "excluded": False,
    "responsibility": "unspecified",
}


def _reply(content: str, finish_reason: str = "stop") -> dict:
    return {
        "id": "chatcmpl_1",
        "object": "chat.completion",
        "created": 0,
        "model": "free-test-model",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": finish_reason,
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
    }


def _provider(source: str, handler) -> CompatibleProvider:
    client = openai.OpenAI(
        api_key="test-key-secret",
        base_url=PROVIDER_DEFAULTS[source][0],
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    return CompatibleProvider(
        client=client, source=source, model="free-test-model", max_output_tokens=1000
    )


def test_compatible_provider_parses_json_and_fenced_json() -> None:
    fenced = f"```json\n{json.dumps({'requirements': [GOOD]})}\n```"
    ext = _provider("gemini", lambda _: httpx2.Response(200, json=_reply(fenced))).extract(
        "We need a contact form.", "website"
    )
    assert ext.source == "gemini"
    assert [p.title for p in ext.proposals] == ["Contact form"]
    assert ext.usage.total_tokens == 20


def test_compatible_provider_retries_once_on_invalid_json() -> None:
    calls = []

    def handler(_):
        calls.append(1)
        body = "not json" if len(calls) == 1 else json.dumps({"requirements": [GOOD]})
        return httpx2.Response(200, json=_reply(body))

    ext = _provider("groq", handler).extract("We need a contact form.", "website")
    assert len(calls) == 2
    assert ext.usage.total_tokens == 40
    assert [p.title for p in ext.proposals] == ["Contact form"]


def test_compatible_provider_never_leaks_keys_on_errors() -> None:
    response = httpx2.Response(401, json={"error": {"message": "bad key test-key-secret"}})
    with pytest.raises(ProviderError) as caught:
        _provider("openrouter", lambda _: response).extract("We need a blog.", None)
    assert caught.value.code == "provider_error"
    assert "test-key-secret" not in str(caught.value)


def test_build_provider_selects_defaults_and_ollama_needs_no_key() -> None:
    assert build_provider(Settings(_env_file=None, llm_provider="gemini")) is None
    assert build_provider(Settings(_env_file=None, llm_provider="groq")) is None
    assert build_provider(Settings(_env_file=None, llm_provider="openrouter")) is None
    ollama = build_provider(Settings(_env_file=None, llm_provider="ollama"))
    assert isinstance(ollama, CompatibleProvider)


def test_hosted_free_provider_without_key_returns_503() -> None:
    app = create_app(Settings(_env_file=None, environment="test", llm_provider="gemini"))
    client = TestClient(app)
    res = client.post("/api/v1/analyses", json={"brief": "We need a website."})
    assert (res.status_code, res.json()["code"]) == (503, "provider_not_configured")


def test_gemini_accepts_its_usual_key_name(clean_env) -> None:
    clean_env.setenv("GEMINI_API_KEY", "placeholder-not-real")
    provider = build_provider(Settings(_env_file=None, llm_provider="gemini"))
    assert isinstance(provider, CompatibleProvider)
    assert provider._client.api_key == "placeholder-not-real"


def test_the_briefready_key_wins_over_the_gemini_one(clean_env) -> None:
    clean_env.setenv("GEMINI_API_KEY", "placeholder-other")
    settings = Settings(_env_file=None, llm_provider="gemini", llm_api_key="placeholder-main")
    assert build_provider(settings)._client.api_key == "placeholder-main"


def test_a_gemini_key_alone_changes_nothing(clean_env) -> None:
    """Client text goes to Google only when the provider is chosen, never because a key exists."""
    clean_env.setenv("GEMINI_API_KEY", "placeholder-not-real")
    assert isinstance(build_provider(Settings(_env_file=None)), FixtureProvider)
    assert build_provider(Settings(_env_file=None, llm_provider="groq")) is None


def test_gemini_key_is_blank_or_masked(clean_env) -> None:
    clean_env.setenv("GEMINI_API_KEY", "  ")
    assert build_provider(Settings(_env_file=None, llm_provider="gemini")) is None
    clean_env.setenv("GEMINI_API_KEY", "placeholder-not-real")
    assert "placeholder-not-real" not in repr(Settings(_env_file=None))
