"""The analysis workflow: extract, validate, decide, review, answer, export.

All state changes go through ``_refresh``, which re-derives every verdict from the sources
and revokes any approval whose underlying requirement or evidence changed.
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app import __version__
from app.schemas.analysis import (
    Analysis,
    AnalysisWarning,
    AnswerResult,
    AuditEvent,
    Brief,
    ContradictionStatement,
    ContradictionView,
    Decision,
    Deliverable,
    Item,
    Meta,
    ProjectTypeInfo,
    Review,
    ReviewStatus,
    SourceText,
    TokenUsage,
)
from app.schemas.proposals import ProposedRequirement
from app.services.brief import compile_brief
from app.services.decisions.clarify import asked_rule, judge_reply
from app.services.decisions.engine import assess, build_questions, find_rule, infer_project_type
from app.services.decisions.readiness import compute_readiness, decision_debt
from app.services.llm.base import Extraction, ExtractionProvider, ProviderError
from app.services.sessions import SessionStore
from app.services.validation.contradictions import (
    Contradiction,
    find_contradictions,
    settles,
    superseded_spans,
)
from app.services.validation.firewall import (
    CLIENT_ACTS,
    FREELANCER_ACTS,
    Verdict,
    evaluate,
    evidence_at,
)
from app.services.validation.scopes import analyse
from app.services.validation.sources import Source
from app.services.validation.text import QuoteMatch

logger = logging.getLogger(__name__)

MAX_ANSWERS = 50
MAX_AUDIT_EVENTS = 500
_DELIVERABLE_KINDS = ("deliverable", "feature", "content", "support")
_ANSWER_KINDS = {
    "BUDGET": "budget",
    "DEADLINE": "timeline",
    "PLATFORM": "technology",
    "STACK": "technology",
    "SUPPORT": "support",
    "CONTENT": "content",
    "PAGES": "deliverable",
    "DELIVERABLES": "deliverable",
    "FEATURES": "feature",
}


class WorkflowError(Exception):
    """A request that cannot be carried out, with a stable code for clients."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@dataclass
class _Record:
    """A requirement as proposed or edited, before any verdict."""

    id: str
    proposal: ProposedRequirement
    wording_source: str
    topic: str | None = None
    review: Review = field(default_factory=Review)
    revision: int = 1
    fingerprint: tuple | None = None


@dataclass
class _State:
    created_at: datetime
    project_type: ProjectTypeInfo
    sources: list[Source]
    source_views: list[SourceText]
    records: list[_Record]
    meta: Meta
    resolved_by: dict[str, str] = field(default_factory=dict)
    audit: list[AuditEvent] = field(default_factory=list)
    # Derived by _refresh:
    verdicts: dict[str, Verdict] = field(default_factory=dict)
    contradictions: list[Contradiction] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)

    def log(self, actor: str, kind: str, detail: str, item_id: str | None = None) -> None:
        event = AuditEvent(at=_now(), actor=actor, type=kind, detail=detail, item_id=item_id)
        self.audit = [*self.audit, event][-MAX_AUDIT_EVENTS:]


def _now() -> datetime:
    return datetime.now(UTC)


class AnalysisService:
    def __init__(
        self,
        provider: Callable[[], ExtractionProvider],
        store: SessionStore,
        max_concurrent: int,
    ) -> None:
        self._provider, self._store = provider, store
        self._slots = threading.BoundedSemaphore(max_concurrent)

    # ---- commands ----

    def create(self, brief: str, project_type: str | None) -> Analysis:
        started = time.perf_counter()
        inferred = None if project_type else infer_project_type(brief)
        if not self._slots.acquire(blocking=False):
            raise ProviderError("busy", "Too many analyses are running. Try again shortly.", 503)
        try:
            extraction = self._provider().extract(brief, project_type or inferred)
        finally:
            self._slots.release()

        now = _now()
        origin = "user_selected" if project_type else "inferred" if inferred else "unknown"
        state = _State(
            created_at=now,
            project_type=ProjectTypeInfo(value=project_type or inferred, source=origin),
            sources=[Source("brief", "CLIENT_QUOTE", brief)],
            source_views=[
                SourceText(
                    id="brief",
                    type="CLIENT_QUOTE",
                    text=brief,
                    verification="PASTED_REQUEST",
                    added_at=now,
                )
            ],
            records=_records(extraction),
            meta=_meta(extraction, 0),
        )
        state.log("system", "analysis_created", f"{len(state.records)} requirements proposed")
        _refresh(state)
        state.meta.duration_ms = round((time.perf_counter() - started) * 1000)
        session = self._store.get(self._store.add(state))
        logger.info(
            "analysis created source=%s items=%d tokens=%d duration_ms=%d",
            state.meta.proposal_source,
            len(state.records),
            state.meta.usage.total_tokens,
            state.meta.duration_ms,
        )
        with session.lock:
            return _view(session)

    def get(self, analysis_id: str) -> Analysis:
        session = self._store.get(analysis_id)
        with session.lock:
            return _view(session)

    def delete(self, analysis_id: str) -> None:
        self._store.delete(analysis_id)

    def brief(self, analysis_id: str) -> Brief:
        return compile_brief(self.get(analysis_id))

    def change_project_type(self, analysis_id: str, project_type: str) -> Analysis:
        """Use another checklist. The items and answers stay; nothing is sent to a model."""
        session = self._store.get(analysis_id)
        with session.lock:
            state = session.value
            state.project_type = ProjectTypeInfo(value=project_type, source="user_selected")
            state.log("freelancer", "project_type_changed", project_type)
            _refresh(state)
            return _view(session)

    def review(
        self, analysis_id: str, item_id: str, status: ReviewStatus, revision: int, note: str | None
    ) -> Analysis:
        session = self._store.get(analysis_id)
        with session.lock:
            state = session.value
            record = _find(state, item_id, revision)
            if status == "APPROVED" and state.verdicts[item_id].classification != "CONFIRMED":
                raise WorkflowError(
                    409,
                    "item_not_confirmed",
                    "Only requirements confirmed by client evidence can be approved.",
                )
            record.review = Review(status=status, note=note, reviewed_at=_now())
            state.log("freelancer", "review_changed", status, item_id)
            return _view(session)

    def edit(
        self,
        analysis_id: str,
        item_id: str,
        revision: int,
        title: str | None,
        description: str | None,
    ) -> Analysis:
        """Change the wording. The evidence stays, and the firewall judges the new wording."""
        session = self._store.get(analysis_id)
        with session.lock:
            state = session.value
            record = _find(state, item_id, revision)
            old = record.proposal
            changes = {
                key: value
                for key, value in (("title", title), ("description", description))
                if value is not None and value != getattr(old, key)
            }
            if changes:
                record.proposal = old.model_copy(update=changes)
                record.wording_source = "HUMAN_EDIT"
                detail = "; ".join(f'{k}: "{getattr(old, k)}" -> "{v}"' for k, v in changes.items())
                state.log("freelancer", "wording_edited", detail, item_id)
                _refresh(state)
            return _view(session)

    def answer(
        self,
        analysis_id: str,
        answer: str,
        decision_id: str | None,
        contradiction_id: str | None,
        item_id: str | None = None,
    ) -> AnswerResult:
        session = self._store.get(analysis_id)
        with session.lock:
            state = session.value
            if len(state.sources) > MAX_ANSWERS:
                raise WorkflowError(409, "too_many_answers", "This analysis has too many answers.")
            if item_id:
                settled, reason = _answer_item(state, answer, item_id)
                return AnswerResult(settled=settled, reason=reason, analysis=_view(session))
            rule = conflict = None
            if decision_id:
                rule = find_rule(state.project_type.value, decision_id)
                if rule is None:
                    raise WorkflowError(404, "decision_not_found", "Unknown decision.")
            else:
                conflict = next((c for c in state.contradictions if c.id == contradiction_id), None)
                if conflict is None:
                    raise WorkflowError(404, "contradiction_not_found", "Unknown contradiction.")

            source = Source(
                id=f"answer-{len(state.sources)}",
                type="CLIENT_RESPONSE",
                text=answer,
                decision_id=decision_id,
                unit=rule.unit if rule else _counted_unit(conflict),
            )
            state.sources.append(source)
            state.source_views.append(
                SourceText(
                    id=source.id,
                    type="CLIENT_RESPONSE",
                    text=answer,
                    verification="FREELANCER_REPORTED",
                    decision_id=decision_id,
                    contradiction_id=contradiction_id,
                    added_at=_now(),
                )
            )
            state.records.append(_answer_record(source, rule, f"req-{len(state.records) + 1}"))
            state.log(
                "freelancer", "answer_recorded", f"{decision_id or contradiction_id}: {answer}"
            )
            if conflict and settles(source, conflict.key):
                state.resolved_by[conflict.key] = source.id
            _refresh(state)
            settled, reason = _outcome(state, decision_id, conflict)
            return AnswerResult(settled=settled, reason=reason, analysis=_view(session))


# ---- building state -----------------------------------------------------------------


def _records(extraction: Extraction) -> list[_Record]:
    unique = {}
    for proposal in extraction.proposals:
        # Nobody "provides" a budget, a date or something that is left out.
        if proposal.excluded or proposal.kind in ("budget", "payment", "timeline"):
            proposal = proposal.model_copy(update={"responsibility": "unspecified"})
        key = (proposal.title.casefold(), proposal.excluded, tuple(proposal.evidence_quotes))
        unique.setdefault(key, proposal)
    return [
        _Record(
            f"req-{number}", proposal, "AI_SUGGESTION" if extraction.model else "SYSTEM_DERIVED"
        )
        for number, proposal in enumerate(unique.values(), start=1)
    ]


def _meta(extraction: Extraction, duration_ms: int) -> Meta:
    usage = extraction.usage
    return Meta(
        engine_version=__version__,
        proposal_source=extraction.source,
        used_fallback=extraction.fallback,
        model=extraction.model,
        prompt_version=extraction.prompt_version,
        prompt_sha256=extraction.prompt_sha256,
        usage=TokenUsage(
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            total_tokens=usage.total_tokens,
        ),
        rejected_proposals=extraction.rejected,
        duration_ms=duration_ms,
    )


def _answer_item(state: _State, answer: str, item_id: str) -> tuple[bool, str]:
    """A firm reply takes the unclear item's place. Anything else leaves the item open."""
    record = next((r for r in state.records if r.id == item_id), None)
    if record is None:
        raise WorkflowError(404, "item_not_found", "Unknown requirement.")
    asked = asked_rule(_item(state, record))
    if asked is None:
        raise WorkflowError(409, "item_not_asked", "This requirement has no open question.")

    source = Source(id=f"answer-{len(state.sources)}", type="CLIENT_RESPONSE", text=answer)
    state.sources.append(source)
    state.source_views.append(
        SourceText(
            id=source.id,
            type="CLIENT_RESPONSE",
            text=answer,
            verification="FREELANCER_REPORTED",
            item_id=item_id,
            added_at=_now(),
        )
    )
    state.log("freelancer", "answer_recorded", f"{record.proposal.title}: {answer}", item_id)
    excluded, reason = judge_reply(asked, answer)
    if excluded is not None:
        reply = _answer_record(source, None, f"req-{len(state.records) + 1}")
        reply.topic = record.topic or record.proposal.title
        reply.proposal = reply.proposal.model_copy(
            update={"excluded": excluded, "kind": record.proposal.kind}
        )
        state.records.append(reply)
        record.review = Review(
            status="REJECTED", note="Replaced by the client's answer.", reviewed_at=_now()
        )
    _refresh(state)
    return excluded is not None, reason


def _answer_record(source: Source, rule, item_id: str) -> _Record:
    text = source.text.strip()
    client, freelancer = CLIENT_ACTS.search(text), FREELANCER_ACTS.search(text)
    owner = "unspecified"
    if bool(client) != bool(freelancer):
        owner = "client" if client else "freelancer"
    analysis = analyse(source.text)
    kind = _ANSWER_KINDS.get(rule.id.split("-", 1)[1], "other") if rule else "other"
    proposal = ProposedRequirement(
        title=text[:200],
        kind=kind,
        evidence_quotes=[source.text],
        excluded=any(s.type == "NEGATION" and not s.about_possession for s in analysis.scopes),
        responsibility=owner,
    )
    return _Record(item_id, proposal, "CLIENT_RESPONSE", topic=rule.name if rule else None)


def _counted_unit(conflict: Contradiction) -> str | None:
    return conflict.key.removeprefix("count:") if conflict.subject == "count" else None


def _find(state: _State, item_id: str, revision: int) -> _Record:
    record = next((r for r in state.records if r.id == item_id), None)
    if record is None:
        raise WorkflowError(404, "item_not_found", "Unknown requirement.")
    if record.revision != revision:
        raise WorkflowError(
            409, "stale_revision", "This requirement changed since you loaded it. Reload it first."
        )
    return record


def _refresh(state: _State) -> None:
    state.contradictions = find_contradictions(state.sources, state.resolved_by)
    contradicted = frozenset().union(*(c.spans for c in state.contradictions))
    replaced = superseded_spans(state.sources, state.resolved_by)
    state.decisions = assess(state.project_type.value, state.sources, state.contradictions)
    for record in state.records:
        verdict = evaluate(record.proposal, state.sources, contradicted, replaced)
        state.verdicts[record.id] = verdict
        fingerprint = (
            record.proposal.model_dump_json(),
            verdict.classification,
            tuple(f.rule_id for f in verdict.findings),
            tuple((e.source_id, e.start, e.end) for e in verdict.evidence),
        )
        if record.fingerprint is not None and fingerprint != record.fingerprint:
            record.revision += 1
            if record.review.status == "APPROVED":
                record.review = Review()
                state.log(
                    "system",
                    "approval_revoked",
                    "The wording, evidence or verdict changed after approval.",
                    record.id,
                )
        record.fingerprint = fingerprint


def _outcome(
    state: _State, decision_id: str | None, conflict: Contradiction | None
) -> tuple[bool, str]:
    if conflict:
        if any(c.key == conflict.key for c in state.contradictions):
            return False, "The answer does not clearly state which version is right."
        return True, "The answer settles the contradiction."
    decision = next(d for d in state.decisions if d.id == decision_id)
    if decision.status == "RESOLVED":
        return True, "The answer settles this decision."
    rule = find_rule(state.project_type.value, decision_id)
    if any(c.key in rule.conflicts for c in state.contradictions):
        return False, "The answer contradicts an earlier statement. Ask which one is right."
    return (
        False,
        f"The answer is not specific or firm enough. Needed: {decision.resolution_condition}",
    )


# ---- views --------------------------------------------------------------------------


def _view(session) -> Analysis:
    state: _State = session.value
    items = [_item(state, record) for record in state.records]
    return Analysis(
        analysis_id=session.id,
        created_at=state.created_at,
        expires_at=datetime.fromtimestamp(session.expires_at, UTC),
        project_type=state.project_type,
        sources=list(state.source_views),
        items=items,
        contradictions=[
            ContradictionView(
                id=c.id,
                subject=c.subject,
                statements=[
                    ContradictionStatement(
                        source_id=s.source_id, quote=s.quote, start=s.start, end=s.end
                    )
                    for s in c.statements
                ],
                explanation=c.explanation,
                question=c.question,
            )
            for c in state.contradictions
        ],
        decisions=state.decisions,
        decision_debt=decision_debt(state.decisions),
        questions=build_questions(state.decisions, state.contradictions, items),
        readiness=compute_readiness(
            state.project_type.value, state.decisions, state.contradictions, items
        ),
        deliverables=[
            Deliverable(
                item_id=i.id,
                title=i.title,
                status="CONFIRMED" if i.classification == "CONFIRMED" else "TO_BE_CONFIRMED",
                review_status=i.review.status,
                evidence=i.evidence,
            )
            for i in items
            if i.kind in _DELIVERABLE_KINDS
            and not i.excluded
            and i.responsibility != "client"
            and i.review.status != "REJECTED"
        ],
        warnings=_warnings(state),
        audit_log=list(state.audit),
        meta=state.meta.model_copy(),
    )


def _item(state: _State, record: _Record) -> Item:
    proposal, verdict = record.proposal, state.verdicts[record.id]
    return Item(
        id=record.id,
        title=proposal.title,
        description=proposal.description,
        evidence=verdict.evidence,
        status="supported" if verdict.classification == "CONFIRMED" else "needs_review",
        validation_notes=[finding.explanation for finding in verdict.findings],
        classification=verdict.classification,
        kind=proposal.kind,
        excluded=proposal.excluded,
        responsibility=proposal.responsibility,
        topic=record.topic,
        source_type=verdict.source_type,
        wording_source=record.wording_source,
        findings=verdict.findings,
        rules_passed=verdict.rules_passed,
        related_decision_ids=[
            decision.id
            for decision in state.decisions
            if any(
                e.source_id == d.source_id and e.start < d.end and d.start < e.end
                for e in verdict.evidence
                for d in decision.evidence
            )
        ],
        review=record.review.model_copy(),
        revision=record.revision,
    )


def _warnings(state: _State) -> list[AnalysisWarning]:
    return [
        AnalysisWarning(
            code="possible_prompt_injection",
            message="This text addresses an AI. It was ignored as evidence.",
            evidence=evidence_at(source.id, source.text, QuoteMatch(scope.start, scope.end, True)),
        )
        for source in state.sources
        for scope in analyse(source.text).scopes
        if scope.type == "INJECTION"
    ][:10]
