"""A piece of text that can hold evidence: the brief, or one freelancer-reported answer."""

from dataclasses import dataclass
from typing import Literal

SourceType = Literal["CLIENT_QUOTE", "CLIENT_RESPONSE"]


@dataclass(frozen=True, slots=True)
class Source:
    id: str
    type: SourceType
    text: str
    decision_id: str | None = None
    # Unit a bare number stands for ("Eight" as the answer to "How many pages?").
    unit: str | None = None
