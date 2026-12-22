"""Find places where the client says two incompatible things about the same commitment.

Only firm statements count, and only when both are about the same subject. A different
number about a different thing, or a different date for a different milestone, is not a
conflict. The conflict is reported, never resolved here: that needs the client.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations

from app.services.validation.firewall import CLIENT_ACTS, FREELANCER_ACTS, Span, nearest_purpose
from app.services.validation.lexicon import (
    CONCEPTS,
    EXCLUSIVE_PLATFORMS,
    GENERIC,
    PURPOSES,
    STOPWORDS,
    TECHNOLOGIES,
    WRITTEN_IN,
)
from app.services.validation.quantities import Quantity, quantities_between
from app.services.validation.scopes import Analysis, Clause, Scope, analyse
from app.services.validation.sources import Source
from app.services.validation.text import utf16_index, word_list

_COUNTED = frozenset(
    (
        "page",
        "concept",
        "revision",
        "language",
        "logo",
        "option",
        "template",
        "screen",
        "role",
        "user",
    )
)
_PARTIAL = re.compile(
    r"\b(?:extra|additional|another|more|other|further|first|last|each|every|plus|(?<!each )(?<!all )of the|of our)\s*$",
    re.IGNORECASE,
)
_DOLLARS = frozenset(("$", "USD", "CAD", "AUD", "NZD", "SGD", "HKD"))
# Comparing is pairwise; a real brief never repeats one subject this often.
_MAX_COMPARED = 60
_FEATURES = word_list(
    """
    payments user_accounts blog contact_form search newsletter booking gallery shop analytics seo
    chat multilingual dashboard notifications map file_upload logo business_cards brand_guidelines
    hosting
    """
)
_OWNED = ("copy", "photos", "hosting", "domain", "logo")
_LABELS = {"copy": "the text content", "photos": "the photos", "logo": "the logo"}
_OTHER_MILESTONE = re.compile(
    r"\b(?:design|draft|mock-?ups?|wireframes?|concepts?|content|photos?|copy|texts?|beta|prototype|"
    r"kick-?off|start|begin|meeting|call|review|feedback|sign off|phase|first version|test|demo)\b",
    re.IGNORECASE,
)
# "no payments" refuses the feature; "don't change the logo" does not.
_REFUSES = re.compile(
    r"^(?:(?:do|does|did|will|would|should|is|are)(?:n['’]?t|\s+not)\s+(?:\w+ly\s+)?(?:need|want|"
    r"require|include|add|like|be|have|any|accept|accepting|allow|allowing|using)|no|not|without|skip|avoid|exclud(?:e|ing)|leave out|"
    r"no ?(?:body|one) (?:needs|wants)|never)\b\s*(?:(?:a|an|any|the|to|be)\s+)*"
    # "No email login" refuses one kind of login, so only empty qualifiers may stand here.
    r"(?:(?:online|real|separate|extra|additional|such|new|full|dedicated|kind of|type of)\s+)?$",
    re.IGNORECASE,
)
_NARROWED = re.compile(r"^\s*(?:by|for|on|in|with|via|from|at|yet|until|when|if)\b", re.IGNORECASE)
_BUILT_ON = re.compile(
    r"\b(?:in|on|with|use|using|an?|want|need|be|prefer|choose)\s+$", re.IGNORECASE
)
_PAYS_LAST = re.compile(
    r"\b(?:never|not|nothing|\w+n['’]t)\b(?P<what>[^.;\n]{0,30}?)\b(?:pay|paid)\b(?P<object>[^.;\n]{0,30}?)"
    r"\bbefore (?:the |final )?(?:delivery|completion|launch|handover|go-?live|it is (?:done|live))\b",
    re.IGNORECASE,
)
_REMAINDER = re.compile(r"\b(?:rest|remaining|remainder|balance|final|second|last)\b", re.I)
_SHARED_WORK = re.compile(r"\b(?:some|part|half|most|partly|together|english|french|other)\b", re.I)
_PHASE = re.compile(r"\bphase\s+(\w+)", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Statement:
    source_id: str
    quote: str
    start: int
    end: int


@dataclass(frozen=True)
class Contradiction:
    id: str
    subject: str
    key: str
    statements: list[Statement]
    explanation: str
    question: str
    spans: frozenset[Span] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True)
class Fact:
    """One firm thing the client said. Facts with the same key can be compared."""

    subject: str
    key: str
    label: str
    span: Span
    clause: Clause
    quantity: Quantity | None = None
    choice: str | None = None
    about: frozenset[str] = frozenset()  # what a deadline is for, when the client says


def find_contradictions(
    sources: Sequence[Source], resolved_by: Mapping[str, str] | None = None
) -> list[Contradiction]:
    """``resolved_by`` maps a contradiction key to the answer that settled it."""
    facts, _ = _split_superseded(sources, resolved_by or {})
    texts = {source.id: source.text for source in sources}
    found = []
    for key in dict.fromkeys(fact.key for fact in facts):
        group = [fact for fact in facts if fact.key == key][:_MAX_COMPARED]
        clashes = [(a, b) for a, b in combinations(group, 2) if _conflict(a, b)]
        if clashes:
            found.append(_describe(clashes, texts))
    return found


def superseded_spans(sources: Sequence[Source], resolved_by: Mapping[str, str]) -> frozenset[Span]:
    """Statements a later client answer replaced with something different."""
    return frozenset(fact.span for fact in _split_superseded(sources, resolved_by)[1])


def settles(answer: Source, key: str) -> bool:
    """Does this answer make a firm statement about the contradicted subject?"""
    return any(fact.key == key for fact in extract_facts([answer]))


def _split_superseded(
    sources: Sequence[Source], resolved_by: Mapping[str, str]
) -> tuple[list[Fact], list[Fact]]:
    order = {source.id: index for index, source in enumerate(sources)}
    facts = extract_facts(sources)
    current, replaced = [], []
    for fact in facts:
        winner = resolved_by.get(fact.key)
        if winner is None or order[fact.span[0]] >= order.get(winner, 0):
            current.append(fact)
        elif any(
            other.span[0] == winner and other.key == fact.key and _conflict(fact, other)
            for other in facts
        ):
            replaced.append(fact)
    return current, replaced


# ---- fact extraction ----------------------------------------------------------------


def extract_facts(sources: Iterable[Source]) -> list[Fact]:
    facts: list[Fact] = []
    for source in sources:
        analysis = analyse(source.text)
        for clause in analysis.clauses:
            facts += _amount_facts(source, analysis, clause)
            facts += _choice_facts(source.id, analysis, clause)
            facts += _responsibility_facts(source.id, analysis, clause)
    return facts


def _firm(analysis: Analysis, position: int) -> bool:
    return not analysis.scopes_at(position)


def _amount_facts(source: Source, analysis: Analysis, clause: Clause):
    sid, text = source.id, analysis.text
    for q in quantities_between(text, clause.start, clause.end):
        if q.kind == "number" and source.unit:
            q = replace(q, kind="count", unit=source.unit)
        if q.approx:
            continue
        if not _firm(analysis, q.start):
            continue
        if q.kind not in ("money", "percent", "date", "duration") and q.unit not in _COUNTED:
            continue
        label = text[q.start : q.end]
        span = (sid, q.start, q.end)
        before = text[max(clause.start, q.start - 120) : q.start]
        purposes = nearest_purpose(text, q, clause.start, clause.end)
        if q.kind == "money" and "BUDGET" in purposes and q.cadence is None:
            phase = _PHASE.search(text, clause.start, clause.end)
            key = f"budget:{phase.group(1).lower()}" if phase else "budget"
            yield Fact("budget", key, label, span, clause, q)
        elif q.kind == "percent" and "DEPOSIT" in purposes:
            yield Fact("payment_terms", "deposit", label, span, clause, q)
        elif q.kind == "count" and q.unit in _COUNTED and q.cadence is None:
            if not _PARTIAL.search(before) and not _PARTIAL.search(q.qualifier):
                qualifier = f" {q.qualifier}" if q.unit == "page" and q.qualifier else ""
                yield Fact("count", f"count:{q.unit}{qualifier}", label, span, clause, q)
        elif q.kind in ("date", "duration") and "TIMELINE" in purposes:
            segment = re.split(r",\s", before)[-1]
            if not _OTHER_MILESTONE.search(segment):
                about = _named_objects(segment)
                yield Fact("timeline", f"timeline:{q.kind}", label, span, clause, q, about=about)

    for pattern, purposes in PURPOSES:
        if purposes != {"DEPOSIT"}:
            continue
        for match in pattern.finditer(text, clause.start, clause.end):
            scope = analysis.scope_at(match.start(), "NEGATION")
            if scope and _refuses(text, scope, match):
                span = (sid, *match.span())
                yield Fact("payment_terms", "deposit", match.group(), span, clause, choice="no")

    late = _PAYS_LAST.search(text, clause.start, clause.end)
    if (
        late
        and not _REMAINDER.search(late.group())
        and not analysis.scope_at(late.start(), "HEDGE", "INJECTION")
    ):
        span = (sid, *late.span())
        yield Fact("payment_terms", "deposit", late.group(), span, clause, choice="no")


def _choice_facts(sid: str, analysis: Analysis, clause: Clause):
    text = analysis.text
    named = [("feature", name, CONCEPTS[name]) for name in _FEATURES]
    named += [("technology", name, pattern) for name, pattern in TECHNOLOGIES.items()]
    for subject, name, pattern in named:
        for match in pattern.finditer(text, clause.start, clause.end):
            span = (sid, *match.span())
            key = f"{subject}:{name}"
            language = WRITTEN_IN.get(name)
            scope = analysis.scope_at(match.start(), "NEGATION")
            if scope:
                hedged = analysis.scope_at(match.start(), "HEDGE", "INJECTION")
                if not hedged and _refuses(text, scope, match):
                    yield Fact(subject, key, match.group(), span, clause, choice="no")
            elif _firm(analysis, match.start()):
                yield Fact(subject, key, match.group(), span, clause, choice="yes")
                if language:
                    key = f"technology:{language}"
                    yield Fact(subject, key, match.group(), span, clause, choice="yes")
                if name in EXCLUSIVE_PLATFORMS and _BUILT_ON.search(
                    text[max(0, match.start() - 20) : match.start()]
                ):
                    yield Fact(
                        "technology",
                        "technology:platform",
                        match.group(),
                        span,
                        clause,
                        choice=name,
                    )


def _named_objects(segment: str) -> frozenset[str]:
    """ "Deadline poster" and "Deadline social templates" are two deadlines, not a conflict."""
    cue = next(
        (m for p, tags in PURPOSES if "TIMELINE" in tags for m in [p.search(segment)] if m), None
    )
    words = re.findall(r"[^\W\d_]{3,}", segment[cue.end() :].lower()) if cue else []
    return frozenset(w for w in words if w not in GENERIC and w not in STOPWORDS)


def _refuses(text: str, scope: Scope, match: re.Match) -> bool:
    if scope.about_possession or _NARROWED.match(text[match.end() : match.end() + 20]):
        return False
    cue_at = text.rfind(scope.cue, 0, match.start())
    if cue_at < scope.start:  # "payments are not needed", "GPS? No way."
        return True
    return bool(_REFUSES.match(text[cue_at : match.start()]))


def _responsibility_facts(sid: str, analysis: Analysis, clause: Clause):
    text = analysis.text
    if _SHARED_WORK.search(text, clause.start, clause.end):
        return
    for party, pattern in (("client", CLIENT_ACTS), ("freelancer", FREELANCER_ACTS)):
        act = pattern.search(text, clause.start, clause.end)
        if not act or not _firm(analysis, act.end() - 1):
            continue
        for name in _OWNED:
            match = CONCEPTS[name].search(text, clause.start, clause.end)
            if match:
                span = (sid, *match.span())
                yield Fact("responsibility", f"owner:{name}", party, span, clause, choice=party)


# ---- comparison and reporting -------------------------------------------------------


def _conflict(a: Fact, b: Fact) -> bool:
    if a.quantity is None or b.quantity is None:
        # A stated deposit against "no deposit" also lands here.
        return (a.choice or "yes") != (b.choice or "yes")
    if a.about and b.about and not a.about & b.about:
        return False
    p, q = a.quantity, b.quantity
    if p.date and q.date:
        return _dates_differ(p.date, q.date)
    if p.kind == q.kind == "money" and p.unit != q.unit and not _maybe_same_currency(p, q):
        return True
    if (p.kind, p.unit) != (q.kind, q.unit) and not p.kind == q.kind == "money":
        return p.kind == q.kind == "duration" and _days(p) != _days(q) and _far_apart(p, q)
    low_a, high_a = _interval(p)
    low_b, high_b = _interval(q)
    return high_a < low_b or high_b < low_a


def _maybe_same_currency(p: Quantity, q: Quantity) -> bool:
    """A bare "$" may be any dollar, so it does not contradict one that is spelled out."""
    return "$" in (p.unit, q.unit) and {p.unit, q.unit} <= _DOLLARS


def _interval(q: Quantity) -> tuple[float, float]:
    if q.bound == "max":
        return float("-inf"), q.high
    if q.bound == "min":
        return q.low, float("inf")
    return q.low, q.high


def _days(q: Quantity) -> float:
    return q.high * {"month": 30, "workday": 1.4}.get(q.unit, 1)


def _far_apart(p: Quantity, q: Quantity) -> bool:
    comparable = {"day", "month", "workday"}
    if not {p.unit, q.unit} <= comparable:
        return False
    low, high = sorted((_days(p), _days(q)))
    return high > 1.2 * low


def _dates_differ(a: tuple, b: tuple) -> bool:
    if len(a) != 3 or len(b) != 3 or not (isinstance(a[1], int) and isinstance(b[1], int)):
        return False  # weekdays, quarters and ambiguous dates cannot be compared safely
    if a[0] and b[0] and a[0] != b[0]:
        return True
    if a[1] != b[1]:
        return True
    return isinstance(a[2], int) and isinstance(b[2], int) and a[2] != b[2]


def _describe(clashes: list[tuple[Fact, Fact]], texts: dict[str, str]) -> Contradiction:
    a, b = clashes[0]
    involved = list(dict.fromkeys(fact for pair in clashes for fact in pair))
    statements = list(dict.fromkeys(_statement(fact, texts) for fact in involved))
    explanation, question = _wording(a, b)
    return Contradiction(
        id="con-" + re.sub(r"\W+", "-", a.key).strip("-"),
        subject=a.subject,
        key=a.key,
        statements=statements,
        explanation=explanation,
        question=question,
        spans=frozenset(fact.span for fact in involved),
    )


def _statement(fact: Fact, texts: dict[str, str]) -> Statement:
    text = texts[fact.span[0]]
    start, end = fact.clause.sentence_start, fact.clause.sentence_end
    return Statement(
        fact.span[0], text[start:end], utf16_index(text, start), utf16_index(text, end)
    )


def _wording(a: Fact, b: Fact) -> tuple[str, str]:
    names = {
        "budget": "the budget",
        "count": "the number of " + a.key.removeprefix("count:") + "s",
        "timeline": "the deadline",
        "payment_terms": "the deposit",
    }
    if a.subject == "responsibility":
        thing = _LABELS.get(a.key.removeprefix("owner:"), a.key.removeprefix("owner:"))
        return (
            f"One statement says the {a.label} handles {thing}, another says the {b.label} does.",
            f"Who will provide {thing}: you or us?",
        )
    if a.key == "technology:platform":
        return (
            f'The brief asks for both "{a.label}" and "{b.label}" as the platform.',
            f"Which platform should we build on: {a.label} or {b.label}?",
        )
    if a.quantity and b.quantity:
        name = names[a.subject]
        return (
            f'The brief gives two different values for {name}: "{a.label}" and "{b.label}".',
            f"Which is correct for {name}: {a.label} or {b.label}?",
        )
    wanted = a if a.choice != "no" else b
    return (
        f'The brief both asks for and rules out "{wanted.label}".',
        f'Do you want "{wanted.label}" included in this project, yes or no?',
    )
