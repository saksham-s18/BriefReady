"""What a public demo depends on: a provider that may fail, a proxy in front, one origin."""

import json
import time

import httpx2
import openai
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.main import build_providers, create_app
from app.schemas.proposals import ProposedRequirement
from app.services.llm.base import Extraction, ProviderError
from app.services.llm.compatible_provider import CompatibleProvider
from app.services.llm.fallback import FallbackProvider
from app.services.llm.fixture import extract_offline
from app.services.validation.contradictions import find_contradictions
from tests.helpers import brief
from tests.test_compatible_provider import GOOD, _reply


class Failing:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        raise self.error


def _client(provider=None, **settings) -> TestClient:
    settings = Settings(_env_file=None, environment="test", **settings)
    return TestClient(create_app(settings, provider=provider))


# ---- provider failures ----


@pytest.mark.parametrize("code", ["provider_timeout", "provider_busy", "provider_invalid_output"])
def test_a_failed_model_falls_back_and_says_so(clean_env, code) -> None:
    client = _client(FallbackProvider(Failing(ProviderError(code, "no"))))
    body = client.post("/api/v1/analyses", json={"brief": "We need a blog."}).json()
    assert body["meta"]["proposal_source"] == "offline_rules"
    assert body["meta"]["used_fallback"] is True
    assert [i["title"] for i in body["items"]] == ["Blog"]


def test_a_working_model_is_not_marked_as_fallback(clean_env) -> None:
    class Works:
        def extract(self, brief, project_type):
            return Extraction([ProposedRequirement(title="Blog")], source="gemini")

    body = _client(FallbackProvider(Works())).post("/api/v1/analyses", json={"brief": "A blog."})
    assert body.json()["meta"]["used_fallback"] is False


def test_programming_errors_are_not_hidden_by_the_fallback() -> None:
    with pytest.raises(TypeError):
        FallbackProvider(Failing(TypeError("bug"))).extract("We need a blog.", None)


def _gemini(handler, **kwargs) -> CompatibleProvider:
    client = openai.OpenAI(
        api_key="x",
        base_url="https://example.test/",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    return CompatibleProvider(
        client=client, source="gemini", model="gemini-3-flash", max_output_tokens=1000, **kwargs
    )


def test_an_overloaded_model_is_replaced_by_the_backup_model() -> None:
    seen = []

    def handler(request):
        seen.append(json.loads(request.content)["model"])
        if len(seen) == 1:
            return httpx2.Response(503, json={})
        return httpx2.Response(200, json=_reply(json.dumps({"requirements": [GOOD]})))

    extraction = _gemini(handler, backup_model="gemini-lite").extract("We need a form.", None)
    assert seen == ["gemini-3-flash", "gemini-lite"]
    assert len(extraction.proposals) == 1


def test_a_bad_key_is_not_retried() -> None:
    seen = []

    def handler(_):
        seen.append(1)
        return httpx2.Response(401, json={})

    with pytest.raises(ProviderError):
        _gemini(handler, backup_model="gemini-lite").extract("We need a form.", None)
    assert len(seen) == 1


def test_retries_share_one_time_budget() -> None:
    def handler(_):
        time.sleep(0.2)
        return httpx2.Response(503, json={})

    started = time.monotonic()
    with pytest.raises(ProviderError):
        _gemini(handler, max_retries=50, budget_seconds=0.5).extract("We need a form.", None)
    assert time.monotonic() - started < 1.5


# ---- hosting ----


def test_frontend_and_api_share_one_origin(clean_env, tmp_path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>BriefReady</title>", encoding="utf-8")
    (tmp_path / "assets" / "a.js").write_text("1", encoding="utf-8")
    client = _client(static_dir=str(tmp_path))
    page = client.get("/")
    assert "BriefReady" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/samples").status_code == 200
    assert client.get("/../pyproject.toml").status_code == 404


def test_security_headers_are_on_every_response(clean_env) -> None:
    for path in ("/health", "/nope"):
        headers = _client().get(path).headers
        assert headers["x-content-type-options"] == "nosniff"
        assert "frame-ancestors 'none'" in headers["content-security-policy"]


def test_any_proxy_mode_uses_the_address_the_proxy_added(clean_env) -> None:
    client = _client(trusted_proxies=["*"], rate_limit_per_minute=1)

    def post(forwarded: str) -> int:
        headers = {"X-Forwarded-For": forwarded}
        return client.post("/api/v1/analyses", json={"brief": "A."}, headers=headers).status_code

    assert post("1.1.1.1") == 200
    assert post("2.2.2.2") == 200
    assert post("9.9.9.9, 1.1.1.1") == 429  # a forged first hop does not help


# ---- rules found while judging the demo ----


@pytest.mark.parametrize(
    ("text", "conflict"),
    [
        ("Our budget is $4,000. The budget is 4000 rupees.", True),
        ("Our budget is €4,000. The budget is £4,000.", True),
        ("Our budget is $4,000. The budget is USD 4,000.", False),
        ("Our budget is $4,000. The budget is 5000 USD.", True),
        ("Our budget is $4,000. The deposit is 4000 rupees.", False),
    ],
)
def test_budgets_in_different_currencies_conflict(text, conflict) -> None:
    assert bool(find_contradictions([brief(text)])) is conflict


@pytest.mark.parametrize(
    ("text", "unwanted"),
    [
        ("We need a website. It should feel like Airbnb.", "airbnb"),
        ("We need a website. Something modern, like Apple.", "apple"),
        ("We need a website. Our competitor uses Shopify.", "shopify"),
        ("We need a website. Make it look like a Shopify store.", "shopify"),
    ],
)
def test_references_are_not_offered_as_scope(text, unwanted) -> None:
    assert not [p.title for p in extract_offline(text) if unwanted in p.title.lower()]


def test_real_wishes_with_like_still_are() -> None:
    titles = [p.title for p in extract_offline("We would like Shopify. We'd like a fountain.")]
    assert titles == ["Shopify", "Fountain"]


def test_offline_mode_reads_a_website_with_a_list() -> None:
    text = "Website for my gym with a class timetable and trainer profiles."
    assert [p.title for p in extract_offline(text)] == ["Class timetable", "Trainer profiles"]


# ---- a second company as backup ----


class Answers:
    def __init__(self, source: str) -> None:
        self.source, self.calls = source, 0

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        self.calls += 1
        return Extraction([ProposedRequirement(title="Blog")], source=self.source)


def test_the_second_provider_answers_when_the_first_fails() -> None:
    groq = Answers("groq")
    extraction = FallbackProvider(Failing(ProviderError("provider_timeout", "no")), groq).extract(
        "We need a blog.", None
    )
    assert (extraction.source, extraction.fallback) == ("groq", False)


def test_the_second_provider_sees_nothing_while_the_first_works() -> None:
    groq = Answers("groq")
    assert FallbackProvider(Answers("gemini"), groq).extract("A blog.", None).source == "gemini"
    assert groq.calls == 0


def test_offline_rules_answer_when_both_providers_fail() -> None:
    broken = Failing(ProviderError("provider_busy", "no"))
    extraction = FallbackProvider(broken, broken).extract("We need a blog.", None)
    assert (extraction.source, extraction.fallback) == ("offline_rules", True)


def test_a_backup_is_used_only_when_chosen_and_both_share_the_time_limit(clean_env) -> None:
    clean_env.setenv("GEMINI_API_KEY", "placeholder-a")
    clean_env.setenv("GROQ_API_KEY", "placeholder-b")
    alone = build_providers(Settings(_env_file=None, llm_provider="gemini"))
    assert [p._source for p in alone] == ["gemini"]
    both = build_providers(
        Settings(_env_file=None, llm_provider="gemini", llm_backup_provider="groq")
    )
    assert [(p._source, p._client.api_key) for p in both] == [
        ("gemini", "placeholder-a"),
        ("groq", "placeholder-b"),
    ]
    assert sum(p._budget for p in both) <= 24


def test_the_main_key_and_model_are_never_given_to_the_backup(clean_env) -> None:
    settings = Settings(
        _env_file=None,
        llm_provider="gemini",
        llm_api_key="placeholder-main",
        llm_model="gemini-x",
        llm_base_url="https://main.test/",
        llm_backup_provider="groq",
    )
    assert [p._source for p in build_providers(settings)] == ["gemini"]
    settings.groq_api_key = SecretStr("placeholder-b")
    backup = build_providers(settings)[1]
    assert backup._client.api_key == "placeholder-b"
    assert backup._model == "openai/gpt-oss-120b"
    assert "groq.com" in str(backup._client.base_url)


def test_groq_gets_a_strict_schema_and_low_reasoning() -> None:
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return httpx2.Response(200, json=_reply(json.dumps({"requirements": [GOOD]})))

    client = openai.OpenAI(
        api_key="x",
        base_url="https://example.test/",
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    CompatibleProvider(
        client=client, source="groq", model="openai/gpt-oss-120b", max_output_tokens=1000
    ).extract("We need a form.", None)
    schema = sent["response_format"]["json_schema"]
    assert schema["strict"] is True
    assert schema["schema"]["additionalProperties"] is False
    assert schema["schema"]["properties"]["requirements"]["items"]["additionalProperties"] is False
    assert sent["reasoning_effort"] == "low"
