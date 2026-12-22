"""Turn the client's own ambiguity into questions, and judge what they reply.

Only ambiguity in the client's words is asked about. When an item failed because the AI added
or misread something, the client has nothing to explain, so the freelancer rewords it instead.
"""

import re
from collections.abc import Sequence

from app.schemas.analysis import Decision, Finding, Item
from app.services.validation.lexicon import VAGUE
from app.services.validation.scopes import analyse

_YES_NO = ("SEM-04", "EV-05")
_ASKS = {
    "SEM-08": "Which option do you want?",
    "SEM-07": "What exactly do you mean? An example or a number helps.",
    "QTY-02": "What is the exact figure?",
    "SEM-04": 'Should "{title}" be part of this project, yes or no?',
    "EV-05": 'Should "{title}" be part of this project, yes or no?',
}
_NO = re.compile(
    r"^\W*(?:no|nope|not needed)\b(?! (?:problem|worries|doubt|rush|hurry))", re.IGNORECASE
)
_YES = re.compile(r"^\W*(?:yes|yep|yeah|sure|please do|definitely)\b", re.IGNORECASE)
_BARE = re.compile(
    r"^\W*(?:yes|yep|yeah|sure|please do|definitely|no|nope|not needed)"
    r"(?:\W+(?:please|thanks|thank you))?\W*$",
    re.IGNORECASE,
)
_NOT_SURE = re.compile(r"\b(?:not (?:yet )?(?:sure|decided)|un(?:sure|decided)|tb[cd])\b", re.I)


def asked_rule(item: Item) -> str | None:
    """The rule to ask about, or ``None`` when the client cannot help with this item."""
    failed = {finding.rule_id for finding in item.findings}
    if (
        item.classification != "UNCLEAR"
        or item.review.status == "REJECTED"
        or item.excluded
        or item.source_type != "CLIENT_QUOTE"
        or not item.evidence
        or not failed <= _ASKS.keys()
    ):
        return None
    return next(rule for rule in _ASKS if rule in failed)


def item_questions(items: Sequence[Item], decisions: Sequence[Decision]) -> list[dict]:
    """Drafts for ``build_questions``. Points that an open decision already asks are skipped."""
    still_open = {d.id for d in decisions if d.status in ("MISSING", "UNCLEAR")}
    drafts, seen = [], set()
    for item in items:
        rule = asked_rule(item)
        if rule is None or still_open.intersection(item.related_decision_ids):
            continue
        finding = next(f for f in item.findings if f.rule_id == rule)
        quote = item.evidence[0]
        key = (quote.source_id, quote.start, rule, finding.trigger)
        if rule not in _YES_NO:  # one vague phrase is explained once, however many items use it
            if key in seen:
                continue
            seen.add(key)
        # The whole sentence, because a partial quote can hide the client's own condition.
        said = " ".join((quote.context or quote.quote).split()).strip(" .!")
        drafts.append(
            {
                "text": f'You wrote "{said}". {_ask(rule, item, finding)}',
                "why": finding.explanation,
                "priority": "high",
                "impacts": ["scope"],
                "item_id": item.id,
            }
        )
    return drafts


def _ask(rule: str, item: Item, finding: Finding) -> str:
    word = finding.trigger.lower() if finding.trigger.istitle() else finding.trigger
    if rule == "SEM-07" and word and not re.fullmatch(r"(?:some|any)\w*", word, re.IGNORECASE):
        return f'What does "{word}" mean to you? An example or a number helps.'
    return _ASKS[rule].format(title=item.title)


def judge_reply(rule: str, text: str) -> tuple[bool | None, str]:
    """``(excluded, reason)``. ``excluded`` is ``None`` when the reply does not settle the item."""
    scopes = {
        scope.type
        for scope in analyse(text).scopes
        if not (scope.type == "NEGATION" and scope.about_possession)
    }
    refuses = bool(_NO.match(text)) or "NEGATION" in scopes
    if "INJECTION" in scopes:
        return None, "The reply addresses an AI instead of answering."
    if "HEDGE" in scopes or _NOT_SURE.search(text):
        return None, "The reply is not firm. Ask for a clear yes or no."
    if _YES.match(text) and refuses:
        return None, "The reply says both yes and no. Ask which one is right."
    if rule not in _YES_NO and _BARE.match(text):
        return None, "The question needs more than a yes or no."
    vague = VAGUE.search(text)
    if vague and not refuses:
        return None, f'"{vague.group()}" can still mean different things to each side.'
    return refuses, "The reply settles this item."
