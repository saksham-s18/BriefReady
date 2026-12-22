"""What an extraction provider may hand to the backend.

This is untrusted input. It deliberately has no field for classification, certainty,
readiness or offsets: the backend computes all of those itself.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RequirementKind = Literal[
    "feature",
    "deliverable",
    "technology",
    "content",
    "budget",
    "payment",
    "timeline",
    "support",
    "other",
]
Responsibility = Literal["client", "freelancer", "unspecified"]


class ProposedRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    kind: RequirementKind = "other"
    evidence_quotes: list[str] = Field(default_factory=list, max_length=8)
    excluded: bool = False
    responsibility: Responsibility = "unspecified"
