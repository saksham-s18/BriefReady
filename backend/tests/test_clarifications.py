"""Unclear items become questions for the client, and a firm answer settles the item."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.proposals import ProposedRequirement as P
from app.services.llm.base import Extraction, ProviderError
from app.services.llm.fallback import FallbackProvider
from app.services.llm.fixture import SAMPLES

TEXT = (
    "We need a website with a contact form. If budget permits, add online ordering. "
    "It should look modern. We do not need a blog. Our budget is $5,000."
)
PROPOSALS = (
    P(title="Contact form", kind="feature", evidence_quotes=["a contact form"]),
    P(title="Online ordering", kind="feature", evidence_quotes=["add online ordering"]),
    P(title="Modern look", kind="other", evidence_quotes=["It should look modern."]),
    P(title="Stripe", kind="technology", evidence_quotes=["online ordering"]),
    P(title="Live chat", kind="feature", evidence_quotes=[]),
    P(
        title="No blog",
        kind="feature",
        excluded=True,
        responsibility="client",
        evidence_quotes=["We do not need a blog."],
    ),
    P(
        title="$5,000",
        kind="budget",
        responsibility="client",
        evidence_quotes=["Our budget is $5,000."],
    ),
)


class Fixed:
    def __init__(self, *proposals: P) -> None:
        self.proposals, self.calls = proposals, 0

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        self.calls += 1
        return Extraction(list(self.proposals), source="gemini", model="m")


@pytest.fixture
def client(clean_env) -> TestClient:
    settings = Settings(_env_file=None, environment="test")
    return TestClient(create_app(settings, provider=Fixed(*PROPOSALS)))


def start(client: TestClient, text: str = TEXT, **body) -> dict:
    response = client.post("/api/v1/analyses", json={"brief": text, **body})
    assert response.status_code == 200, response.text
    return response.json()


def find(analysis: dict, title: str) -> dict:
    return next(i for i in analysis["items"] if i["title"] == title)


def question_for(analysis: dict, title: str) -> dict | None:
    item_id = find(analysis, title)["id"]
    return next((q for q in analysis["questions"] if q["item_id"] == item_id), None)


def reply(client: TestClient, analysis: dict, title: str, text: str) -> dict:
    response = client.post(
        f"/api/v1/analyses/{analysis['analysis_id']}/answers",
        json={"answer": text, "item_id": find(analysis, title)["id"]},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_conditional_and_vague_items_are_asked_about(client) -> None:
    analysis = start(client)
    ordering = question_for(analysis, "Online ordering")
    assert "Online ordering" in ordering["text"]
    assert "If budget permits" in ordering["text"]
    assert "modern" in question_for(analysis, "Modern look")["text"]


def test_only_the_clients_own_ambiguity_is_asked_about(client) -> None:
    """The client must not be asked to explain an idea that the AI made up."""
    analysis = start(client)
    for title in ("Contact form", "Stripe", "Live chat", "No blog"):
        assert question_for(analysis, title) is None


def test_questions_stay_ranked_with_critical_ones_first(client) -> None:
    questions = start(client)["questions"]
    order = ["critical", "high", "medium"]
    assert [q["rank"] for q in questions] == list(range(1, len(questions) + 1))
    ranks = [order.index(q["priority"]) for q in questions]
    assert ranks == sorted(ranks)


def test_a_point_already_covered_by_an_open_decision_is_asked_once(clean_env) -> None:
    text = "We need a website. Build it quickly."
    provider = Fixed(P(title="Quick", kind="timeline", evidence_quotes=["Build it quickly."]))
    app = create_app(Settings(_env_file=None, environment="test"), provider=provider)
    questions = start(TestClient(app), text, project_type="website")["questions"]
    assert sum("Build it quickly" in q["text"] for q in questions) == 1


@pytest.mark.parametrize(
    "text", ["Yes, please include it in the first version.", "Yes", "Yes please"]
)
def test_a_yes_puts_the_item_in_scope_after_approval(client, text) -> None:
    result = reply(client, start(client), "Online ordering", text)
    assert result["settled"] is True
    analysis = result["analysis"]
    assert question_for(analysis, "Online ordering") is None
    assert find(analysis, "Online ordering")["review"]["status"] == "REJECTED"
    answered = next(i for i in analysis["items"] if i["topic"] == "Online ordering")
    assert answered["classification"] == "CONFIRMED"
    assert answered["excluded"] is False
    assert answered["source_type"] == "CLIENT_RESPONSE"
    assert answered["review"]["status"] == "PENDING"  # a human still approves it


@pytest.mark.parametrize("text", ["No, leave it out.", "No", "No thanks", "We do not need it."])
def test_a_no_is_recorded_as_not_included(client, text) -> None:
    result = reply(client, start(client), "Online ordering", text)
    assert result["settled"] is True
    answered = next(i for i in result["analysis"]["items"] if i["topic"] == "Online ordering")
    assert (answered["classification"], answered["excluded"]) == ("CONFIRMED", True)


@pytest.mark.parametrize(
    "text", ["Maybe later.", "Not sure yet", "Something nice", "If it is cheap"]
)
def test_a_vague_reply_leaves_the_item_open(client, text) -> None:
    analysis = start(client)
    result = reply(client, analysis, "Online ordering", text)
    assert result["settled"] is False
    assert result["reason"]
    assert question_for(result["analysis"], "Online ordering")
    assert len(result["analysis"]["items"]) == len(analysis["items"])


def test_answers_need_exactly_one_known_target(client) -> None:
    analysis = start(client)
    url = f"/api/v1/analyses/{analysis['analysis_id']}/answers"
    item_id = find(analysis, "Online ordering")["id"]
    assert client.post(url, json={"answer": "Yes", "item_id": "req-99"}).status_code == 404
    both = {"answer": "Yes", "item_id": item_id, "decision_id": "WEB-PAGES"}
    assert client.post(url, json=both).status_code == 422
    settled = {"answer": "Yes", "item_id": find(analysis, "Contact form")["id"]}
    assert client.post(url, json=settled).status_code == 409


def test_budgets_and_exclusions_have_no_responsible_party(client) -> None:
    analysis = start(client)
    for title in ("$5,000", "No blog"):
        assert find(analysis, title)["responsibility"] == "unspecified"
        assert find(analysis, title)["classification"] == "CONFIRMED"


def test_the_project_type_can_be_corrected_without_a_new_analysis(client) -> None:
    analysis = start(client)
    url = f"/api/v1/analyses/{analysis['analysis_id']}"
    changed = client.patch(url, json={"project_type": "web_app"})
    assert changed.status_code == 200
    body = changed.json()
    assert body["project_type"] == {"value": "web_app", "source": "user_selected"}
    assert all(d["id"].startswith("APP-") for d in body["decisions"])
    assert [i["id"] for i in body["items"]] == [i["id"] for i in analysis["items"]]
    assert client.patch(url, json={"project_type": "boat"}).status_code == 422


# ---- public samples do not use up the free quota ----


def test_a_public_sample_is_read_by_the_model_once() -> None:
    model = Fixed(P(title="Website"))
    provider = FallbackProvider(model)
    sample = SAMPLES[0]
    first = provider.extract(sample.brief, sample.project_type)
    assert provider.extract(sample.brief, sample.project_type) == first
    assert model.calls == 1


def test_client_messages_are_never_kept_for_reuse() -> None:
    model = Fixed(P(title="Website"))
    provider = FallbackProvider(model)
    provider.extract("We need a website.", None)
    provider.extract("We need a website.", None)
    assert model.calls == 2


def test_a_failed_reading_of_a_sample_is_tried_again() -> None:
    class Flaky(Fixed):
        def extract(self, brief, project_type):
            result = super().extract(brief, project_type)
            if self.calls == 1:
                raise ProviderError("provider_busy", "no")
            return result

    provider = FallbackProvider(Flaky(P(title="Website")))
    sample = SAMPLES[0]
    assert provider.extract(sample.brief, None).fallback is True
    assert provider.extract(sample.brief, None).source == "gemini"
