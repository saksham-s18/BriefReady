"""Commitment readiness: a documented rule table, not a score.

NOT_READY_TO_QUOTE                 project type unknown, no confirmed requirement, a
                                   contradiction, or an open critical decision
READY_FOR_PRELIMINARY_ESTIMATION   none of the above
READY_FOR_CONFIRMED_SCOPING        additionally no open high-priority decision, and every
                                   requirement has been approved or rejected by a human
"""

from collections.abc import Sequence

from app.schemas.analysis import Decision, DecisionDebt, Item, Readiness
from app.services.validation.contradictions import Contradiction

_OPEN = ("MISSING", "UNCLEAR")


def decision_debt(decisions: Sequence[Decision]) -> DecisionDebt:
    relevant = [d for d in decisions if d.status != "NOT_APPLICABLE"]
    still_open = [d for d in relevant if d.status in _OPEN]
    return DecisionDebt(
        critical=sum(d.priority == "critical" for d in still_open),
        high=sum(d.priority == "high" for d in still_open),
        medium=sum(d.priority == "medium" for d in still_open),
        resolved=len(relevant) - len(still_open),
        total=len(relevant),
    )


def compute_readiness(
    project_type: str | None,
    decisions: Sequence[Decision],
    contradictions: Sequence[Contradiction],
    items: Sequence[Item],
) -> Readiness:
    still_open = [d for d in decisions if d.status in _OPEN]
    critical = [d for d in still_open if d.priority == "critical"]
    high = [d for d in still_open if d.priority == "high"]
    active = [i for i in items if i.review.status != "REJECTED"]
    confirmed = [i for i in active if i.classification == "CONFIRMED"]
    unclear = [i for i in active if i.classification == "UNCLEAR"]
    unreviewed = [i for i in confirmed if i.review.status != "APPROVED"]

    blockers: list[str] = []
    if project_type is None:
        blockers.append("The project type is unknown, so required decisions cannot be checked.")
    if not confirmed:
        blockers.append("No requirement is confirmed by the client's own words yet.")
    blockers += [f"Contradiction: {c.explanation}" for c in contradictions]
    blockers += [f"Critical decision open: {d.name}. {d.explanation}" for d in critical]

    pending = [f"High-priority decision open: {d.name}. {d.explanation}" for d in high]
    if unreviewed:
        pending.append(
            f"{_plural(len(unreviewed), 'confirmed requirement')} not approved by you yet."
        )
    if unclear:
        pending.append(f"{_plural(len(unclear), 'requirement')} still unclear.")
    minor = [f"Assumption needed: {d.name}." for d in still_open if d.priority == "medium"]

    if blockers:
        state = "NOT_READY_TO_QUOTE"
        reasons, remaining = blockers, pending + minor
        summary = f"Not ready to quote: {_plural(len(blockers), 'blocker')} to clear first."
        if project_type is None:
            summary = "Not ready to quote: choose the project type first."
        next_step = "Ask the client the top questions, then record the answers."
    elif pending:
        state = "READY_FOR_PRELIMINARY_ESTIMATION"
        reasons = [
            "Every critical decision is settled and the client does not contradict themselves."
        ]
        remaining = pending + minor
        summary = "Ready for a preliminary estimate. Do not commit to a fixed price yet."
        next_step = "Settle the open points, then approve or reject every requirement."
    else:
        state = "READY_FOR_CONFIRMED_SCOPING"
        reasons = [
            "Every critical and high-priority decision is settled.",
            "Every requirement has been approved or rejected by you.",
        ]
        remaining = minor
        summary = "Ready for confirmed scoping."
        next_step = "Export the brief and send it to the client for sign-off."

    return Readiness(
        state=state,
        summary=summary,
        reasons=reasons,
        blocking_decision_ids=[d.id for d in critical],
        blocking_contradiction_ids=[c.id for c in contradictions],
        remaining_uncertainties=remaining,
        next_step=next_step,
    )


def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"
