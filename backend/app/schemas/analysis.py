"""Domain and wire models for analyses. Clients rely on these: change them additively."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.proposals import RequirementKind, Responsibility

Classification = Literal["CONFIRMED", "UNCLEAR"]
SourceKind = Literal[
    "CLIENT_QUOTE", "CLIENT_RESPONSE", "AI_SUGGESTION", "HUMAN_EDIT", "SYSTEM_DERIVED"
]


class Evidence(BaseModel):
    """An excerpt of a source. ``source.text.slice(start, end) === quote`` in JavaScript."""

    source_id: str
    quote: str
    start: int
    end: int
    exact: bool
    context: str


class Finding(BaseModel):
    """One firewall rule that stopped a requirement from being confirmed."""

    rule_id: str
    rule_name: str
    trigger: str
    explanation: str
    resulting_status: Classification
    resolution: str


Priority = Literal["critical", "high", "medium"]
Impact = Literal["scope", "timeline", "cost", "quality", "legal"]
DecisionStatus = Literal["RESOLVED", "UNCLEAR", "MISSING", "NOT_APPLICABLE"]


class Decision(BaseModel):
    """One thing that must be settled before scoping, and whether the client settled it."""

    id: str
    name: str
    explanation: str
    priority: Priority
    impacts: list[Impact]
    trigger: str
    resolution_condition: str
    status: DecisionStatus
    evidence: list[Evidence]
    question: str


class Question(BaseModel):
    """Exactly one of ``decision_id``, ``contradiction_id`` and ``item_id`` is set."""

    id: str
    rank: int
    text: str
    why: str
    priority: Priority
    impacts: list[Impact]
    decision_id: str | None = None
    contradiction_id: str | None = None
    item_id: str | None = None


ProjectType = Literal["website", "branding", "web_app"]
ReviewStatus = Literal["PENDING", "APPROVED", "REJECTED", "NEEDS_REVISION"]
ReadinessState = Literal[
    "NOT_READY_TO_QUOTE", "READY_FOR_PRELIMINARY_ESTIMATION", "READY_FOR_CONFIRMED_SCOPING"
]


class SourceText(BaseModel):
    """A text that evidence points into. The text is stored and returned unchanged."""

    id: str
    type: Literal["CLIENT_QUOTE", "CLIENT_RESPONSE"]
    text: str
    verification: Literal["PASTED_REQUEST", "FREELANCER_REPORTED"]
    decision_id: str | None = None
    contradiction_id: str | None = None
    item_id: str | None = None
    added_at: datetime


class Review(BaseModel):
    status: ReviewStatus = "PENDING"
    note: str | None = None
    reviewed_at: datetime | None = None


class Item(BaseModel):
    """One requirement. ``classification`` is the backend's verdict, ``review`` is the human's."""

    id: str
    title: str
    description: str
    evidence: list[Evidence]
    status: Literal["supported", "needs_review"]  # CONFIRMED / UNCLEAR in the draft contract
    validation_notes: list[str]
    classification: Classification
    kind: RequirementKind
    excluded: bool
    responsibility: Responsibility
    topic: str | None
    source_type: SourceKind
    wording_source: SourceKind
    findings: list[Finding]
    rules_passed: list[str]
    related_decision_ids: list[str]
    review: Review
    revision: int


class ContradictionStatement(BaseModel):
    source_id: str
    quote: str
    start: int
    end: int


class ContradictionView(BaseModel):
    id: str
    subject: str
    rule_id: Literal["CON-01"] = "CON-01"
    statements: list[ContradictionStatement]
    explanation: str
    question: str


class DecisionDebt(BaseModel):
    """How many relevant decisions are still open, by priority. Deliberately not a score."""

    critical: int
    high: int
    medium: int
    resolved: int
    total: int


class Readiness(BaseModel):
    state: ReadinessState
    summary: str
    reasons: list[str]
    blocking_decision_ids: list[str]
    blocking_contradiction_ids: list[str]
    remaining_uncertainties: list[str]
    next_step: str


class Deliverable(BaseModel):
    item_id: str
    title: str
    status: Literal["CONFIRMED", "TO_BE_CONFIRMED"]
    review_status: ReviewStatus
    evidence: list[Evidence]


class AnalysisWarning(BaseModel):
    code: Literal["possible_prompt_injection"]
    message: str
    evidence: Evidence


class AuditEvent(BaseModel):
    at: datetime
    actor: Literal["freelancer", "system"]
    type: str
    detail: str
    item_id: str | None = None


class ProjectTypeInfo(BaseModel):
    value: ProjectType | None
    source: Literal["user_selected", "inferred", "unknown"]


class TokenUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    total_tokens: int


class Meta(BaseModel):
    engine_version: str
    proposal_source: str
    used_fallback: bool = False
    model: str | None
    prompt_version: str | None
    prompt_sha256: str | None
    usage: TokenUsage
    rejected_proposals: int
    duration_ms: int
    offset_unit: Literal["utf-16"] = "utf-16"


class Analysis(BaseModel):
    analysis_id: str
    created_at: datetime
    expires_at: datetime
    project_type: ProjectTypeInfo
    sources: list[SourceText]
    items: list[Item]
    contradictions: list[ContradictionView]
    decisions: list[Decision]
    decision_debt: DecisionDebt
    questions: list[Question]
    readiness: Readiness
    deliverables: list[Deliverable]
    warnings: list[AnalysisWarning]
    audit_log: list[AuditEvent]
    meta: Meta


class BriefEntry(BaseModel):
    item_id: str
    title: str
    topic: str | None
    kind: RequirementKind
    responsibility: Responsibility
    source_type: SourceKind
    evidence: list[Evidence]


class OpenEntry(BriefEntry):
    reason: Literal["awaiting_review", "unclear", "needs_revision"]
    notes: list[str]


class Brief(BaseModel):
    """The export. ``confirmed`` and ``excluded`` hold only confirmed *and* approved items."""

    analysis_id: str
    is_final: bool
    readiness: Readiness
    confirmed: list[BriefEntry]
    excluded: list[BriefEntry]
    to_be_confirmed: list[OpenEntry]
    contradictions: list[ContradictionView]
    open_questions: list[Question]
    markdown: str


class AnswerResult(BaseModel):
    settled: bool
    reason: str
    analysis: Analysis
