"""OpenAI-compatible Chat Completions adapter for free & local LLM APIs.

Supports Google Gemini (free tier), Groq (free tier), OpenRouter (free models),
Ollama (free local, no key required), and any custom OpenAI-compatible base URL.
All proposals are still validated by the deterministic Assumption Firewall before use.
"""

import json
import logging
import re
import time
from typing import get_args

import openai
from pydantic import ValidationError

from app.schemas.proposals import ProposedRequirement, RequirementKind, Responsibility
from app.services.llm.base import Extraction, ProviderError, Usage
from app.services.llm.prompts import PROMPT_SHA256, PROMPT_VERSION, SYSTEM_PROMPT, user_message

logger = logging.getLogger(__name__)
MAX_PROPOSALS = 60

PROVIDER_DEFAULTS: dict[str, tuple[str, str]] = {
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "gemini-3-flash-preview",
    ),
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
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
"""  # noqa: E501

# Tried when the main model is overloaded, which happens on free tiers.
BACKUP_MODELS = {"gemini": "gemini-flash-lite-latest", "groq": "openai/gpt-oss-20b"}
_MIN_ATTEMPT_SECONDS = 0.05

_REQUIREMENTS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "kind": {"type": "string", "enum": list(get_args(RequirementKind))},
                    "evidence_quotes": {"type": "array", "items": {"type": "string"}},
                    "excluded": {"type": "boolean"},
                    "responsibility": {"type": "string", "enum": list(get_args(Responsibility))},
                },
                "required": [
                    "title",
                    "description",
                    "kind",
                    "evidence_quotes",
                    "excluded",
                    "responsibility",
                ],
            },
        }
    },
    "required": ["requirements"],
}

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)


class CompatibleProvider:
    def __init__(
        self,
        client: openai.OpenAI,
        source: str,
        model: str,
        max_output_tokens: int,
        max_repair_retries: int = 1,
        backup_model: str | None = None,
        max_retries: int = 1,
        budget_seconds: float = 24,
    ) -> None:
        self._client = client
        self._source = source
        self._model = model
        self._max_output_tokens = max_output_tokens
        self._max_repair_retries = max_repair_retries
        self._backup_model = backup_model
        self._max_retries = max_retries
        self._budget = budget_seconds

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
            max_retries=0,  # retried here instead, so that all attempts share one time budget
        )
        backup = BACKUP_MODELS.get(source)
        return cls(
            client,
            source=source,
            model=model,
            max_output_tokens=max_output_tokens,
            backup_model=backup if backup != model else None,
            max_retries=retries,
            budget_seconds=timeout,
        )

    def extract(self, brief: str, project_type: str | None) -> Extraction:
        attempts = 0
        total_usage = Usage()
        repair_hint: str | None = None
        response = None
        raw = None
        deadline = time.monotonic() + self._budget

        while True:
            response = self._send(brief, project_type, repair_hint, deadline)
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

    def _send(self, brief: str, project_type: str | None, repair_hint: str | None, deadline: float):
        """One answer, retrying overload and timeouts until the time budget is spent."""
        model, attempt = self._model, 0
        while True:
            remaining = max(deadline - time.monotonic(), _MIN_ATTEMPT_SECONDS)
            # Leave time for the backup when the first model hangs.
            timeout = remaining * 0.4 if attempt == 0 and self._max_retries else remaining
            try:
                return self._request(model, brief, project_type, repair_hint, timeout)
            except ProviderError as error:
                attempt += 1
                spent = deadline - time.monotonic() <= _MIN_ATTEMPT_SECONDS
                if not error.retryable or attempt > self._max_retries or spent:
                    raise
                model = self._backup_model or model

    def _request(
        self,
        model: str,
        brief: str,
        project_type: str | None,
        repair_hint: str | None,
        timeout: float,
    ):
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT + "\n" + JSON_CONTRACT_SUFFIX},
            {"role": "user", "content": user_message(brief, project_type)},
        ]
        if repair_hint:
            messages.append({"role": "user", "content": repair_hint})

        kwargs: dict = {
            "model": model,
            "timeout": timeout,
            "messages": messages,
            "max_tokens": self._max_output_tokens,
            "temperature": 0,
        }
        # OpenAI-compatible JSON mode is widely supported across Gemini, Groq, OpenRouter, Ollama.
        if self._source == "gemini":
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "requirements", "schema": _REQUIREMENTS_SCHEMA},
            }
            if "flash" in model:
                # Copying quotes needs no long reasoning: about 4 seconds instead of 30.
                kwargs["reasoning_effort"] = "minimal"
        elif self._source == "groq" and "gpt-oss" in model:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "requirements",
                    "strict": True,
                    "schema": _REQUIREMENTS_SCHEMA,
                },
            }
            kwargs["reasoning_effort"] = "low"
        elif self._source != "openrouter":
            kwargs["response_format"] = {"type": "json_object"}

        try:
            return self._client.chat.completions.create(**kwargs)
        except openai.APITimeoutError as error:
            raise _failure(
                self._source, "provider_timeout", "The AI provider took too long.", error
            ) from None
        except openai.RateLimitError as error:
            raise _failure(
                self._source, "provider_busy", "The AI provider is busy.", error, 503
            ) from None
        except openai.OpenAIError as error:
            raise _failure(
                self._source, "provider_error", "The AI provider failed.", error
            ) from None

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
    failure = ProviderError(code, message, status)
    code_from_host = getattr(error, "status_code", None)
    failure.retryable = code_from_host is None or code_from_host == 429 or code_from_host >= 500
    return failure
