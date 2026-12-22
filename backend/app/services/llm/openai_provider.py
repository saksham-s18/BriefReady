"""OpenAI Responses API adapter with strict structured output."""

import json
import logging
from typing import Literal

import openai
from pydantic import BaseModel, ValidationError

from app.schemas.proposals import ProposedRequirement, RequirementKind
from app.services.llm.base import Extraction, ProviderError, Usage
from app.services.llm.prompts import PROMPT_SHA256, PROMPT_VERSION, SYSTEM_PROMPT, user_message

logger = logging.getLogger(__name__)
MAX_PROPOSALS = 60


class _WireRequirement(BaseModel):
    """Strict output schema: every field required, no length limits (checked afterwards)."""

    title: str
    description: str
    kind: RequirementKind
    evidence_quotes: list[str]
    excluded: bool
    responsibility: Literal["client", "freelancer", "unspecified"]


class _WireRequirements(BaseModel):
    requirements: list[_WireRequirement]


class OpenAIProvider:
    def __init__(self, client: openai.OpenAI, model: str, max_output_tokens: int) -> None:
        self._client, self._model, self._max_output_tokens = client, model, max_output_tokens

    @classmethod
    def create(
        cls, api_key: str, model: str, timeout: float, retries: int, max_output_tokens: int
    ) -> "OpenAIProvider":
        client = openai.OpenAI(api_key=api_key, timeout=timeout, max_retries=retries)
        return cls(client, model, max_output_tokens)

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        response = self._request(brief, project_type)
        raw = self._read(response)
        proposals, rejected = [], 0
        for entry in raw[:MAX_PROPOSALS]:
            try:
                proposals.append(ProposedRequirement.model_validate(entry))
            except ValidationError:
                rejected += 1
        usage = response.usage
        return Extraction(
            proposals=proposals,
            source="openai",
            model=response.model,
            prompt_version=PROMPT_VERSION,
            prompt_sha256=PROMPT_SHA256,
            usage=Usage(usage.input_tokens, usage.output_tokens, usage.total_tokens)
            if usage
            else Usage(),
            rejected=rejected + max(0, len(raw) - MAX_PROPOSALS),
        )

    def _request(self, brief: str, project_type: str | None):
        schema = openai.lib._pydantic.to_strict_json_schema(_WireRequirements)
        try:
            return self._client.responses.create(
                model=self._model,
                instructions=SYSTEM_PROMPT,
                input=[{"role": "user", "content": user_message(brief, project_type)}],
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "requirements",
                        "schema": schema,
                        "strict": True,
                    }
                },
                max_output_tokens=self._max_output_tokens,
                store=False,
            )
        except openai.APITimeoutError as error:
            raise _failure("provider_timeout", "The AI provider took too long.", error) from None
        except openai.RateLimitError as error:
            raise _failure("provider_busy", "The AI provider is busy.", error, 503) from None
        except openai.OpenAIError as error:
            raise _failure("provider_error", "The AI provider failed.", error) from None

    @staticmethod
    def _read(response) -> list:
        """Return the raw requirement list, or fail. Refusals and cut-off output are failures."""
        parts = [
            part for item in response.output if item.type == "message" for part in item.content
        ]
        if any(part.type == "refusal" for part in parts):
            raise ProviderError("provider_refused", "The AI provider declined this request.")
        text = "".join(part.text for part in parts if part.type == "output_text")
        try:
            requirements = json.loads(text)["requirements"]
        except (ValueError, KeyError, TypeError):
            requirements = None
        if response.status != "completed" or not isinstance(requirements, list):
            raise ProviderError(
                "provider_invalid_output", "The AI provider returned an unusable answer."
            )
        return requirements


def _failure(code: str, message: str, error: Exception, status: int = 502) -> ProviderError:
    # Class name and status only: provider messages can echo keys or client text.
    logger.warning(
        "OpenAI request failed: %s status=%s",
        type(error).__name__,
        getattr(error, "status_code", None),
    )
    return ProviderError(code, message, status)
