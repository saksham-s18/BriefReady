"""Decide which scoping decisions are settled, and turn the open ones into questions."""

import re
from collections.abc import Sequence

from app.schemas.analysis import Decision, DecisionStatus, Item, Question
from app.services.decisions.catalogue import CATALOGUE, DecisionRule
from app.services.decisions.clarify import item_questions
from app.services.decisions.signals import Signal
from app.services.validation.contradictions import Contradiction
from app.services.validation.firewall import evidence_at
from app.services.validation.lexicon import VAGUE
from app.services.validation.quantities import parse_quantities
from app.services.validation.scopes import analyse
from app.services.validation.sources import Source
from app.services.validation.text import QuoteMatch

_PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2}
_MAX_EVIDENCE = 3
_NO = re.compile(r"^\W*(?:no|nope|none|not needed|nothing)\b", re.IGNORECASE)
_YES = re.compile(r"^\W*(?:yes|yep|yeah|sure|please)\b", re.IGNORECASE)

_TYPE_CUES: dict[str, list[tuple[re.Pattern, int]]] = {
    kind: [(re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE), weight) for pattern, weight in cues]
    for kind, cues in {
        "website": [
            (r"web ?sites?|landing pages?|web ?pages?|home ?page", 3),
            (r"online (?:shop|store)|e-?commerce|blog|pages", 1),
            (r"wordpress|shopify|wix|squarespace|webflow", 2),
        ],
        "branding": [
            (r"brand(?:ing)?|re-?brand(?:ing)?|visual identity|logo design|new logo", 3),
            (r"logos?|business cards?|brand guidelines|packaging|label|letterheads?|wordmark", 1),
            (r"need (?:a|our) (?:\w+ )?logo", 2),
        ],
        "web_app": [
            (
                r"web[- ]?apps?|web applications?|saas|portals?|dashboards?|internal tool",
                3,
            ),
            (r"apps?|tool|system|software", 2),
            (r"log ?in|sign in|users can|roles?|admin|database", 1),
        ],
    }.items()
}


def infer_project_type(text: str) -> str | None:
    """Score each type by its vocabulary. ``None`` when nothing points anywhere, or on a tie."""
    analysis = analyse(text)
    scores = {
        kind: sum(
            weight
            for pattern, weight in cues
            for match in list(pattern.finditer(text))[:3]
            if not analysis.scope_at(match.start(), "INJECTION", "NEGATION")
        )
        for kind, cues in _TYPE_CUES.items()
    }
    ranked = sorted(scores.items(), key=lambda item: -item[1])
    if ranked[0][1] == 0 or ranked[0][1] == ranked[1][1]:
        return None
    return ranked[0][0]


def rules_for(project_type: str | None) -> tuple[DecisionRule, ...]:
    return CATALOGUE.get(project_type or "", ())


def find_rule(project_type: str | None, decision_id: str) -> DecisionRule | None:
    return next((rule for rule in rules_for(project_type) if rule.id == decision_id), None)


def assess(
    project_type: str | None, sources: Sequence[Source], contradictions: Sequence[Contradiction]
) -> list[Decision]:
    conflicts = {contradiction.key for contradiction in contradictions}
    return [_assess_rule(rule, sources, conflicts) for rule in rules_for(project_type)]


def _assess_rule(rule: DecisionRule, sources: Sequence[Source], conflicts: set[str]) -> Decision:
    signals = [(s, signal) for s in sources for signal in rule.detect(analyse(s.text))]
    answers = [source for source in sources if source.decision_id == rule.id]
    status: DecisionStatus

    if answers:
        latest = answers[-1]
        whole = Signal(0, len(latest.text), _answers(rule, latest))
        signals = [(latest, whole)]
    firm = [(s, signal) for s, signal in signals if signal.firm]

    if rule.trigger and not firm and not _triggered(rule, sources):
        status = "NOT_APPLICABLE"
        firm = signals = []
    elif any(key in conflicts for key in rule.conflicts):
        status = "UNCLEAR"
    elif firm:
        status = "RESOLVED"
    else:
        status = "UNCLEAR" if signals else "MISSING"

    shown = firm if status == "RESOLVED" else signals
    return Decision(
        id=rule.id,
        name=rule.name,
        explanation=rule.explanation,
        priority=rule.priority,
        impacts=list(rule.impacts),
        trigger=rule.trigger_text,
        resolution_condition=rule.resolution,
        status=status,
        evidence=_evidence(shown),
        question=rule.question,
    )


def _triggered(rule: DecisionRule, sources: Sequence[Source]) -> bool:
    return any(True for source in sources for _ in rule.trigger(analyse(source.text)))


def _evidence(signals: list[tuple[Source, Signal]]):
    found = {}
    for source, signal in signals:
        clauses = analyse(source.text).clauses_in(signal.start, signal.end)
        start = min((c.start for c in clauses), default=signal.start)
        end = max((c.end for c in clauses), default=signal.end)
        if (source.id, start) not in found:
            match = QuoteMatch(start, end, True)
            found[source.id, start] = evidence_at(source.id, source.text, match)
        if len(found) == _MAX_EVIDENCE:
            break
    return list(found.values())


def _answers(rule: DecisionRule, answer: Source) -> bool:
    """Does a freelancer-reported answer settle the decision it was given for?"""
    analysis = analyse(answer.text)
    if any(scope.type in ("HEDGE", "INJECTION") for scope in analysis.scopes):
        return False
    if any(signal.firm for signal in rule.detect(analysis)):
        return True
    amounts = parse_quantities(answer.text)
    if rule.answer == "count":
        return any(q.kind == "number" and not q.approx for q in amounts) or bool(
            rule.unit and _is_number_word(answer.text)
        )
    if rule.answer == "money":  # a bare "5000" leaves the currency open
        return any(q.kind == "money" and not q.approx for q in amounts)
    if rule.answer == "time":
        return any(q.kind in ("date", "duration") and not q.approx for q in amounts)
    if rule.answer == "yes_no" and (_NO.match(answer.text) or _YES.match(answer.text)):
        return True
    return not _NO.match(answer.text) and not VAGUE.search(answer.text)


def _is_number_word(text: str) -> bool:
    word = text.strip(" .!").lower()
    return bool(parse_quantities(f"{word} items")) and " " not in word


def build_questions(
    decisions: Sequence[Decision],
    contradictions: Sequence[Contradiction],
    items: Sequence[Item] = (),
) -> list[Question]:
    """Contradictions first, then open decisions and unclear items by priority."""
    drafts: list[dict] = []
    covered: set[str] = set()
    for contradiction in contradictions:
        reopened = [d for d in decisions if contradiction.key in _conflict_keys(d.id)]
        covered.update(decision.id for decision in reopened)
        drafts.append(
            {
                "text": contradiction.question,
                "why": contradiction.explanation,
                "priority": "critical",
                "impacts": reopened[0].impacts if reopened else ["scope"],
                "contradiction_id": contradiction.id,
            }
        )
    still_open = [
        d for d in decisions if d.status in ("MISSING", "UNCLEAR") and d.id not in covered
    ]
    for decision in sorted(still_open, key=lambda d: _PRIORITY_ORDER[d.priority]):
        text = decision.question
        if decision.status == "UNCLEAR" and decision.evidence:
            text = f'You wrote "{decision.evidence[-1].quote.strip(" .")}". {text}'
        drafts.append(
            {
                "text": text,
                "why": decision.explanation,
                "priority": decision.priority,
                "impacts": decision.impacts,
                "decision_id": decision.id,
            }
        )
    drafts += item_questions(items, decisions)
    drafts.sort(key=lambda draft: _PRIORITY_ORDER[draft["priority"]])  # stable
    targets = ("contradiction_id", "decision_id", "item_id")
    return [
        Question(id=f"q-{next(draft[t] for t in targets if t in draft)}", rank=rank, **draft)
        for rank, draft in enumerate(drafts, start=1)
    ]


def _conflict_keys(decision_id: str) -> tuple[str, ...]:
    for rules in CATALOGUE.values():
        for rule in rules:
            if rule.id == decision_id:
                return rule.conflicts
    return ()
