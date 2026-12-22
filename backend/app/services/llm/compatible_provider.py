"""OpenAI-compatible Chat Completions adapter for free & local LLM APIs.

Supports Google Gemini (free tier), Groq (free tier), OpenRouter (free models),
Ollama (free local, no key required), and any custom OpenAI-compatible base URL.
All proposals are still validated by the deterministic Assumption Firewall before use.
"""

import json
import logging
import re

import openai
from pydantic import ValidationError

from app.schemas.proposals import ProposedRequirement
from app.services.llm.base import Extraction, ProviderError, Usage
from app.services.llm.prompts import PROMPT_SHA256, PROMPT_VERSION, SYSTEM_PROMPT, user_message

logger = logging.getLogger(__name__)
MAX_PROPOSALS = 60

PROVIDER_DEFAULTS: dict[str, tuple[str, str]] = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-3-flash-preview"),
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "openrouter": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct:free"),
    "ollama": ("http://localhost:11434/v1", "llama3.2"),
}

JSON_CONTRACT_SUFFIX = """
Return ONLY a single valid JSON object (no prose, no markdown fences) with this exact shape:
{
  "requirements": [
    {
      "title": "short phrase using the client's own words",
      "description": "one sentence restating only what the quote says",
      "kind": "feature | deliverable | technology | content | budget | payment | timeline | support | other",
      "evidence_quotes": ["exact quote copied character for character from the request"],
      "excluded": false,
      "responsibility": "client | freelancer | unspecified"
    }
  ]
}
If there are no requirements, return {"requirements": []}.
"""

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)


class CompatibleProvider:
    def __init__(
        self,
        client: openai.OpenAI,
        source: str,
        model: str,
        max_output_tokens: int,
        max_repair_retries: int = 1,
    ) -> None:
        self._client = client
        self._source = source
        self._model = model
        self._max_output_tokens = max_output_tokens
        self._max_repair_retries = max_repair_retries

    @classmethod
    def create(
        cls,
        source: str,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float,
        retries: int,
        max_output_tokens: int,
    ) -> "CompatibleProvider":
        client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=retries,
        )
        return cls(client, source=source, model=model, max_output_tokens=max_output_tokens)

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        attempts = 0
        total_usage = Usage()
        repair_hint: str | None = None
        response = None
        raw = None

        while True:
            response = self._request(brief, project_type, repair_hint=repair_hint)
            if response.usage:
                total_usage = Usage(
                    total_usage.input_tokens + (response.usage.prompt_tokens or 0),
                    total_usage.output_tokens + (response.usage.completion_tokens or 0),
                    total_usage.total_tokens + (response.usage.total_tokens or 0),
                )
            try:
                raw = self._read(response)
                break
            except ProviderError as error:
                if error.code == "provider_invalid_output" and attempts < self._max_repair_retries:
                    attempts += 1
                    repair_hint = (
                        "Your previous reply was not valid JSON matching the required schema "
                        '{"requirements": [...]}. Return ONLY valid JSON with no extra text.'
                    )
                    logger.info(
                        "Retrying %s extraction after invalid output (attempt %d)",
                        self._source,
                        attempts,
                    )
                    continue
                raise

        proposals, rejected = [], 0
        for entry in raw[:MAX_PROPOSALS]:
            try:
                proposals.append(ProposedRequirement.model_validate(entry))
            except ValidationError:
                rejected += 1

        return Extraction(
            proposals=proposals,
            source=self._source,
            model=getattr(response, "model", None) or self._model,
            prompt_version=PROMPT_VERSION,
            prompt_sha256=PROMPT_SHA256,
            usage=total_usage,
            rejected=rejected + max(0, len(raw) - MAX_PROPOSALS),
        )

    def _request(
        self, brief: str, project_type: str | None, repair_hint: str | None = None
    ):
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT + "\n" + JSON_CONTRACT_SUFFIX},
            {"role": "user", "content": user_message(brief, project_type)},
        ]
        if repair_hint:
            messages.append({"role": "user", "content": repair_hint})

        kwargs: dict = {
            "model": self._model,
            "messages": messages,
            "max_tokens": self._max_output_tokens,
            "temperature": 0,
        }
        # OpenAI-compatible JSON mode is widely supported across Gemini, Groq, OpenRouter, Ollama.
        if self._source != "openrouter":
            kwargs["response_format"] = {"type": "json_object"}

        try:
            return self._client.chat.completions.create(**kwargs)
        except openai.APITimeoutError as error:
            raise _failure(self._source, "provider_timeout", "The AI provider took too long.", error) from None
        except openai.RateLimitError as error:
            raise _failure(self._source, "provider_busy", "The AI provider is busy.", error, 503) from None
        except openai.OpenAIError as error:
            raise _failure(self._source, "provider_error", "The AI provider failed.", error) from None

    @staticmethod
    def _read(response) -> list:
        choices = getattr(response, "choices", None) or []
        if not choices:
            raise ProviderError(
                "provider_invalid_output", "The AI provider returned an unusable answer."
            )
        choice = choices[0]
        message = getattr(choice, "message", None)
        if getattr(message, "refusal", None):
            raise ProviderError("provider_refused", "The AI provider declined this request.")
        content = getattr(message, "content", None) or ""
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        fenced = _FENCE.match(content)
        if fenced:
            content = fenced.group(1)
        try:
            data = json.loads(content)
            requirements = data["requirements"]
        except (ValueError, KeyError, TypeError):
            requirements = None
        if getattr(choice, "finish_reason", None) == "length" or not isinstance(requirements, list):
            raise ProviderError(
                "provider_invalid_output", "The AI provider returned an unusable answer."
            )
        return requirements


def _failure(
    source: str, code: str, message: str, error: Exception, status: int = 502
) -> ProviderError:
    logger.warning(
        "%s request failed: %s status=%s",
        source,
        type(error).__name__,
        getattr(error, "status_code", None),
    )
    return ProviderError(code, message, status)
