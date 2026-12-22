"""The contract between extraction providers and the backend.

Providers only propose. Nothing they return is trusted until the firewall has checked it.
"""

from dataclasses import dataclass, field
from typing import Protocol

from app.schemas.proposals import ProposedRequirement


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


@dataclass(frozen=True)
class Extraction:
    proposals: list[ProposedRequirement]
    source: str
    model: str | None = None
    prompt_version: str | None = None
    prompt_sha256: str | None = None
    usage: Usage = field(default_factory=Usage)
    fallback: bool = False  # the configured model failed and the offline extractor stepped in
    rejected: int = 0  # proposals dropped because they did not match the schema


class ProviderError(Exception):
    """A failure that is safe to show: the message never contains provider internals."""

    def __init__(self, code: str, message: str, status: int = 502) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status
        self.retryable = False


class ExtractionProvider(Protocol):
    def extract(self, brief: str, project_type: str | None) -> Extraction: ...
