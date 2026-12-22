"""The Assumption Firewall.

Input: one untrusted proposal plus the client's own text. Output: a classification the
backend owns, with a finding for every rule that stopped it from being CONFIRMED.
CONFIRMED means no rule failed. There is no score and no override.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import islice, product

from app.schemas.analysis import Classification, Evidence, Finding, SourceKind
from app.schemas.proposals import ProposedRequirement
from app.services.validation.lexicon import (
    CONCEPTS,
    DISTINCTIVE,
    GENERIC,
    NEVER_GENERIC,
    PURPOSES,
    STOPWORDS,
    TECHNOLOGIES,
    VAGUE,
    VAGUE_QUANTITY,
)
from app.services.validation.quantities import (
    Quantity,
    parse_quantities,
    quantities_between,
    singular,
)
from app.services.validation.rules import RULES
from app.services.validation.scopes import Analysis, analyse
from app.services.validation.sources import Source
from app.services.validation.text import (
    QuoteMatch,
    cuts_a_token,
    locate_quote,
    utf16_index,
    word_list,
)

Span = tuple[str, int, int]  # source id, start, end (code points)
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?|\d+")
_MAX_QUOTE_COMBINATIONS = 24

# "our in-house designer Nikhil", "Dr. Hale", but not "our new site"
_CLIENTS_PEOPLE = (
    r"(?:our|my) (?!(?:[\w-]+ ){0,2}(?:site|website|page|app|shop|store|platform|system|tool|"
    r"product|software)\b)(?:[\w-]+ ){0,3}[\w-]+|(?:dr|mr|mrs|ms|prof)\b\.? [\w-]+|she|he"
)
CLIENT_ACTS = re.compile(
    rf"\b(?:we|i|the client|client|{_CLIENTS_PEOPLE})(?:(?:['’]ll| will| can| shall| are going to| am going to)"
    r"(?: also| gladly)?\s+(?:provide|supply|send|write|handle|take care of|share|give you|prepare|"
    r"upload|host|manage|do|shoot|deliver|email|get you|arrange|sort out|cover|"
    r"take (?:\w+ ){0,3}(?:photos|pictures))\b|"
    r"\s+(?:handles|provides|supplies|writes|sends|prepares|manages|hosts|shoots|arranges|"
    r"takes care of)\b|"
    r"(?: may| might| could)(?: also)?\s+(?:provide|supply|send|write|share|handle)\b|"
    r"\s+(?:provide|provides|supply|supplies|write|writes)\s+(?:you\s+)?(?:with\s+)?(?:the|all|our))|"
    r"\b(?:provided|supplied|written|handled|sent) by (?:us|me|the client|our \w+)\b|"
    r"\bcomes? from (?:us|me|our \w+|the \w+s)\b|\b(?:is|are) on us\b|\bwe (?:run|host) (?:it|this|everything)\b|\b\w+ed by (?:us|me|our \w+)\b|\bfrom our side\b",
    re.IGNORECASE,
)
FREELANCER_ACTS = re.compile(
    r"\byou(?:['’]ll| will| should| must| need to| can| are to|['’]d)?\s+(?:also\s+)?(?:provide|"
    r"write|supply|handle|create|source|take care of|host|manage|design|do|come up with)\b|"
    r"\b(?:need|want|expect|like) you to\b|\b(?:the )?(?:freelancer|designer|developer|agency)"
    r"(?:['’]ll| will| should| must| to)\b|\b(?:provided|written|handled|done) by (?:you|the "
    r"(?:freelancer|designer|developer|agency))\b",
    re.IGNORECASE,
)
_CLAIMS_CLIENT = re.compile(
    r"\b(?:client|customer)(?:['’]s)?[- ](?:\w+ )?(?:to |will |must |may |can |already )?(?:provid|suppl|"
    r"writ|send|handl|manag|creat|deliver|host|prepar|shar|responsib|own|has|have)|"
    r"\b(?:by|from) (?:the )?client\b|\bclient[- ](?:provided|supplied)\b",
    re.IGNORECASE,
)
_CLAIMS_FREELANCER = re.compile(
    r"\b(?:freelancer|designer|developer) (?:to |will |must |should )?(?:provid|suppl|writ|send|"
    r"handl|manag|creat|deliver|host|prepar|design|build|responsib)|"
    r"\bby (?:the )?(?:freelancer|designer|developer|agency)\b",
    re.IGNORECASE,
)
_CLAIMS_STATE = re.compile(r"\b(?:already|existing|current(?:ly)?|has|have|owns?)\b", re.IGNORECASE)
_ACTORS = re.compile(
    r"\b(?:the )?(?:client|freelancer|designer|developer|agency)(?:['’]s)?\b", re.I
)
_CADENCE_WORDS = re.compile(
    r"\b(?:per|an?|each|every)\s+(?:hour|day|week|month|quarter|year|page|user|item)\b|"
    r"\b(?:hourly|daily|weekly|monthly|quarterly|yearly|annual(?:ly)?|recurring|one[- ]?time|"
    r"one[- ]?off|lump sum|estimated|approximate(?:ly)?|roughly|around|about|at least|at most|"
    r"no later than|no more than|up to|or so|ceiling|limit(?:ed)?|cap(?:ped)?|max(?:imum)?|"
    r"min(?:imum)?|exceed(?:ing)?)\b",
    re.IGNORECASE,
)
# What may follow a shortened quote only if the quote is extended to include it.
_RESTRICTION = re.compile(
    r"^\W{0,3}(?:outside|unless|except|until|apart from|but not|only (?:if|when|after|once|for)|"
    r"as long as|separately|elsewhere|instead|manually|not)\b[^.;\n]*",
    re.IGNORECASE,
)
_ALTERNATIVE = re.compile(r"^\s*(?:\(|,)?\s*(?:or|/)\s*(?:an? |the |even )?\s*$", re.IGNORECASE)
_DEFAULT_TIMELINE = re.compile(
    r"\b(?:by|within|before|until|than)\s+(?:the |next |this )?$", re.IGNORECASE
)
_IN = re.compile(r"\bin\s+(?:the next )?$", re.IGNORECASE)
# "3 months after launch": launch anchors the period, it is not what the period is for.
_ANCHOR = re.compile(
    r"^\s*(?:from|after|before|following|post|of|since)\s+(?:the |our |we )?$", re.I
)
_LIST = re.compile(r"\b(?P<unit>[^\W\d_]+)\s*(?::|\()\s*(?P<items>[^:.;\n()]+)")
# A cue further away than this is about something else.
_PURPOSE_REACH = 200
_TIMED = ("date", "duration")
_AMOUNTS = ("money", "percent", "date", "duration")


@dataclass(frozen=True)
class Verdict:
    classification: Classification
    findings: list[Finding]
    rules_passed: list[str]
    evidence: list[Evidence]
    source_type: SourceKind
    # Code-point spans that support the claim; used to link it to contradictions.
    used: frozenset[Span] = frozenset()


@dataclass
class _Context:
    """The clauses around one choice of quote occurrences."""

    analyses: dict[str, Analysis]
    spans: list[Span]
    quotes: list[Span]

    def matches(self, pattern: re.Pattern) -> list[Span]:
        return [
            (sid, m.start(), m.end())
            for sid, start, end in self.spans
            for m in pattern.finditer(self.analyses[sid].text, start, end)
        ]

    def text(self, span: Span) -> str:
        return self.analyses[span[0]].text[span[1] : span[2]]

    def quantities(self) -> list[tuple[str, Quantity]]:
        return [
            (sid, q)
            for sid, start, end in self.spans
            for q in quantities_between(self.analyses[sid].text, start, end)
        ]

    def scope(self, span: Span, *types):
        return self.analyses[span[0]].scope_at(span[1], *types)


@dataclass
class _Report:
    findings: list[Finding] = field(default_factory=list)
    # Client words the title relies on, split by whether the title says "yes" or "no" to them.
    asserted: set[Span] = field(default_factory=set)
    refused: set[Span] = field(default_factory=set)

    @property
    def used(self) -> set[Span]:
        return self.asserted | self.refused

    def use(self, spans: Iterable[Span], refused: bool = False) -> None:
        (self.refused if refused else self.asserted).update(spans)

    def fail(self, rule_id: str, trigger: str, explanation: str) -> None:
        if any(f.rule_id == rule_id and f.trigger == trigger for f in self.findings):
            return
        rule = RULES[rule_id]
        self.findings.append(
            Finding(
                rule_id=rule_id,
                rule_name=rule.name,
                trigger=trigger,
                explanation=explanation,
                resulting_status="UNCLEAR",
                resolution=rule.resolution,
            )
        )


def evaluate(
    proposal: ProposedRequirement,
    sources: Sequence[Source],
    contradicted: Iterable[Span] = (),
    superseded: Iterable[Span] = (),
) -> Verdict:
    base = _Report()
    texts = {source.id: source.text for source in sources}
    kinds = {source.id: source.type for source in sources}
    located: list[list[tuple[str, QuoteMatch]]] = []

    if not any(quote.strip() for quote in proposal.evidence_quotes):
        base.fail("EV-01", "", "No client words were offered in support of this.")
    for quote in proposal.evidence_quotes:
        if not quote.strip():
            continue
        found = [(s.id, match) for s in sources for match in locate_quote(s.text, quote)]
        whole = [(i, m) for i, m in found if not cuts_a_token(texts[i], m.start, m.end)]
        if whole:
            located.append(whole)
        elif found:
            base.fail("EV-03", quote, f'The quote "{_short(quote)}" stops in the middle of a word.')
        else:
            base.fail("EV-02", quote, f'The client never wrote "{_short(quote)}".')

    if not located:
        return Verdict("UNCLEAR", base.findings, [], [], "AI_SUGGESTION")

    # A quote may occur more than once: judge every reading and keep the best supported.
    best: tuple[_Report, tuple] | None = None
    for choice in islice(product(*located), _MAX_QUOTE_COMBINATIONS):
        report = _Report(list(base.findings))
        _judge(proposal, _context(choice, texts), report, set(contradicted), set(superseded))
        if best is None or len(report.findings) < len(best[0].findings):
            best = (report, choice)
        if not report.findings:
            break
    report, choice = best

    failed = {finding.rule_id for finding in report.findings}
    source_ids = {sid for sid, _ in choice}
    return Verdict(
        classification="UNCLEAR" if failed else "CONFIRMED",
        findings=report.findings,
        rules_passed=[rule_id for rule_id in RULES if rule_id not in failed],
        evidence=[evidence_at(sid, texts[sid], match) for sid, match in dict.fromkeys(choice)],
        source_type=(
            "CLIENT_QUOTE"
            if any(kinds[sid] == "CLIENT_QUOTE" for sid in source_ids)
            else "CLIENT_RESPONSE"
        ),
        used=frozenset(report.used),
    )


def evidence_at(source_id: str, text: str, match: QuoteMatch) -> Evidence:
    clauses = analyse(text).clauses_in(match.start, match.end)
    start = min((c.sentence_start for c in clauses), default=match.start)
    end = max((c.sentence_end for c in clauses), default=match.end)
    return Evidence(
        source_id=source_id,
        quote=text[match.start : match.end],
        start=utf16_index(text, match.start),
        end=utf16_index(text, match.end),
        exact=match.exact,
        context=text[start:end],
    )


def _context(choice, texts: dict[str, str]) -> _Context:
    analyses = {sid: analyse(texts[sid]) for sid, _ in choice}
    spans: list[Span] = []
    for sid, match in choice:
        for clause in analyses[sid].clauses_in(match.start, match.end):
            span = (sid, clause.start, clause.end)
            if span not in spans:
                spans.append(span)
    return _Context(analyses, spans, [(sid, m.start, m.end) for sid, m in choice])


def _short(text: str, limit: int = 80) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ---- the judgement ------------------------------------------------------------------


def _judge(
    proposal: ProposedRequirement,
    ctx: _Context,
    report: _Report,
    contradicted: set[Span],
    superseded: set[Span],
) -> None:
    for span in ctx.quotes:
        injection = ctx.scope(span, "INJECTION")
        if injection:
            report.fail(
                "EV-04",
                injection.cue,
                "This text addresses the AI instead of describing the project.",
            )

        clause = ctx.analyses[span[0]].clauses_in(span[1], span[2])[-1]
        rest = _RESTRICTION.match(ctx.analyses[span[0]].text[span[2] : clause.end])
        if rest:
            omitted = rest.group().strip()
            report.fail("EV-06", omitted, f'The quote leaves out "{_short(omitted)}".')

    _check_title(proposal, ctx, report)
    _check_description(proposal, ctx, report)
    _check_responsibility(proposal, ctx, report)
    _check_vagueness(proposal, ctx, report)
    _check_modality(proposal, ctx, report)

    for spans, rule_id, message in (
        (contradicted, "CON-01", "The client says something different elsewhere."),
        (superseded, "CON-02", "A later client answer replaced this statement."),
    ):
        hit = next((s for s in sorted(spans) if any(_overlap(s, u) for u in report.used)), None)
        if hit and hit[0] in ctx.analyses:
            report.fail(rule_id, ctx.text(hit), message)


def _overlap(a: Span, b: Span) -> bool:
    return a[0] == b[0] and a[1] < b[2] and b[1] < a[2]


_SUFFIXES = tuple(
    word_list(
        "isation ization ation ating iance iant able ible ance ally ings ing ment ate ion ly al ed er"
    )
)


def _stem(word: str) -> str:
    word = singular(re.sub(r"['’]s?$", "", word.lower()))
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[: -len(suffix)]
            break
    if len(word) > 4 and word[-1] == word[-2]:
        word = word[:-1]
    return word.rstrip("e") if len(word) > 3 else word


def _context_stems(ctx: _Context) -> dict[str, list[Span]]:
    stems: dict[str, list[Span]] = {}
    for span in ctx.matches(_WORD):
        stems.setdefault(_stem(ctx.text(span)), []).append(span)
    return stems


def _in(position: int, spans: Iterable[tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in spans)


def _check_title(proposal: ProposedRequirement, ctx: _Context, report: _Report) -> None:
    title = proposal.title
    own = analyse(title)

    def refuses(position: int) -> bool:
        return own.scope_at(position, "NEGATION") is not None

    stems = _context_stems(ctx)
    quantities = parse_quantities(title)
    handled = [mask for q in quantities for mask in q.masks]
    handled += [m.span() for m in _CADENCE_WORDS.finditer(title)]
    handled += [m.span() for m in _ACTORS.finditer(title)]
    supported = bool(quantities)

    for quantity in quantities:
        _check_quantity(quantity, title, ctx, report, refused=refuses(quantity.start))

    for name, pattern in TECHNOLOGIES.items():
        for match in pattern.finditer(title):
            if _in(match.start(), handled):
                continue
            handled.append(match.span())
            supported = True
            _check_technology(name, pattern, title, ctx, report, refuses(match.start()))

    for name, pattern in CONCEPTS.items():
        for match in pattern.finditer(title):
            found = ctx.matches(pattern)
            if found and not _in(match.start(), handled):
                handled += [
                    (match.start() + word.start(), match.start() + word.end())
                    for word in _WORD.finditer(match.group())
                    if word.group().lower() not in DISTINCTIVE
                ]
                supported = True
                report.use(found, refuses(match.start()))
                _check_alternatives(name, pattern, found, title, ctx, report)

    missing: list[str] = []
    generic: list[tuple[str, bool]] = []
    for match in _WORD.finditer(title):
        word = match.group().lower()
        if _in(match.start(), handled) or word in STOPWORDS or len(word) < 2:
            continue
        found = stems.get(_stem(word))
        if word in GENERIC and word not in NEVER_GENERIC:
            generic.append((word, refuses(match.start())))
            continue
        supported = True
        if found:
            report.use(found, refuses(match.start()))
            continue
        purposes = _purposes_of(word)
        if purposes:
            # With an amount present, the amount check compares purposes precisely.
            if not any(q.kind in _AMOUNTS for q in quantities):
                _check_purpose_word(word, purposes, ctx, report, refuses(match.start()))
            continue
        missing.append(match.group())

    if missing:
        report.fail(
            "SEM-01",
            ", ".join(missing),
            f'The quoted text does not mention "{", ".join(missing)}".',
        )
    if not supported:
        for word, refused in generic:
            report.use(stems.get(_stem(word), []), refused)
        if not report.used:
            report.fail("SEM-01", title, "The quoted text does not support this statement.")


def _check_technology(
    name: str, pattern: re.Pattern, title: str, ctx: _Context, report: _Report, refused: bool
) -> None:
    found = ctx.matches(pattern)
    if not found:
        report.fail("SEM-02", name, f"The client did not mention {name} here.")
        return
    report.use(found, refused)
    _check_alternatives(name, pattern, found, title, ctx, report)


def _check_alternatives(name, pattern, found, title, ctx, report) -> None:
    for other, other_pattern in (*TECHNOLOGIES.items(), *CONCEPTS.items()):
        if other == name or other_pattern.search(title):
            continue
        for sid, a, b in ctx.matches(other_pattern):
            for fid, c, d in found:
                if sid != fid or a < d and c < b:
                    continue
                low, high = (b, c) if b <= c else (d, a)
                text = ctx.analyses[sid].text
                scope = ctx.analyses[sid].scope_at(a, "NEGATION")
                if low <= high and scope is None and _ALTERNATIVE.match(text[low:high]):
                    trigger = text[min(a, c) : max(b, d)]
                    report.fail(
                        "SEM-08", trigger, f'The client left a choice open: "{_short(trigger)}".'
                    )


def _purposes_of(text: str) -> frozenset[str]:
    return frozenset().union(*(p for pattern, p in PURPOSES if pattern.search(text)))


def _check_purpose_word(
    word: str, purposes: frozenset, ctx: _Context, report: _Report, refused: bool
) -> None:
    for pattern, tags in PURPOSES:
        found = ctx.matches(pattern) if tags & purposes else []
        if found:
            report.use(found, refused)
            return
    report.fail("SEM-05", word, f'Nothing in the quoted text is about "{word}".')


def _gap(text: str, start: int, end: int, cue: tuple[int, int]) -> int:
    """Distance from an amount to a cue. Crossing a comma or "and" counts as distance."""
    between = text[cue[1] : start] if cue[1] <= start else text[end : cue[0]]
    return len(between) + 25 * len(re.findall(r",|\band\b|\bplus\b|\(", between))


def nearest_purpose(text: str, q: Quantity, low: int, high: int) -> frozenset[str]:
    """The purpose cue that belongs to this amount, if any.

    A cue belongs to the amount it is closest to, so in "30% deposit, 70% at the end" the
    deposit says nothing about the 70%.
    """
    irrelevant = {"TIMELINE", "START", "MEETING"} if q.kind in ("money", "percent") else set()
    low, high = max(low, q.start - _PURPOSE_REACH), min(high, q.end + _PURPOSE_REACH)
    rivals = [
        r for r in quantities_between(text, low, high) if r.start != q.start and r.kind in _AMOUNTS
    ]
    best: tuple[int, frozenset[str]] | None = None
    taken: list[tuple[int, int]] = []
    for pattern, purposes in PURPOSES:
        for match in pattern.finditer(text, low, high):
            if _in(match.start(), taken):
                continue  # "can pay" already claimed by an earlier, more specific cue
            taken.append(match.span())
            if purposes <= irrelevant or _ANCHOR.match(text[q.end : match.start()]):
                continue
            distance = _gap(text, q.start, q.end, match.span())
            if any(_gap(text, r.start, r.end, match.span()) < distance for r in rivals):
                continue
            if purposes == {"PRELIMINARY"}:
                return purposes  # "the prototype is due by 15 May" is not the final deadline
            if best is None or distance < best[0]:
                best = (distance, purposes)
    return best[1] if best else frozenset()


def _evidence_purposes(sid: str, q: Quantity, ctx: _Context) -> frozenset[str]:
    analysis = ctx.analyses[sid]
    clause = next(iter(analysis.clauses_in(q.start, q.end)))
    found = nearest_purpose(analysis.text, q, clause.start, clause.end)
    before = analysis.text[clause.start : q.start]
    if (
        not found
        and q.kind in _TIMED
        and (_DEFAULT_TIMELINE.search(before) or (q.kind == "duration" and _IN.search(before)))
    ):
        return frozenset({"TIMELINE"})
    if found & {"DEPOSIT", "BALANCE"}:
        return found | {"PAYMENT"}  # a deposit is a payment; a payment need not be a deposit
    return found


def _check_quantity(
    claim: Quantity,
    claim_text: str,
    ctx: _Context,
    report: _Report,
    track: bool = True,
    refused: bool = False,
) -> None:
    label = claim_text[claim.start : claim.end]
    available = ctx.quantities()
    same = [(sid, q) for sid, q in available if claim.same_amount(q)]
    listed = _listed(claim, ctx) if claim.kind == "count" and not same else None
    if listed:
        if track:
            report.use([listed], refused)
        return
    if not same:
        stated = [ctx.analyses[sid].text[q.start : q.end] for sid, q in available]
        detail = f"The client wrote: {', '.join(stated)}." if stated else "No figure is quoted."
        report.fail("QTY-01", label, f'"{label}" is not what the client wrote. {detail}')
        return

    claimed = nearest_purpose(claim_text, claim, 0, len(claim_text))
    options = []
    for sid, q in same:
        problems = []
        stated = ctx.analyses[sid].text[q.start : q.end]
        if q.approx:
            problems.append(("QTY-02", label, f'The client gave "{stated}" only as an estimate.'))
        if claim.bound != q.bound:
            limits = {"max": "an upper limit", "min": "a minimum", None: "an exact figure"}
            problems.append(
                (
                    "QTY-02",
                    label,
                    f'The client gave "{stated}" as {limits[q.bound]}, not {limits[claim.bound]}.',
                )
            )
        if claim.cadence != q.cadence:
            names = {None: "without saying how often", "once": "as a one-time amount"}
            said = names.get(q.cadence, f"per {q.cadence}")
            problems.append(("QTY-03", label, f'The client stated "{stated}" {said}.'))
        if claim.kind in _AMOUNTS and claimed:
            actual = _evidence_purposes(sid, q, ctx)
            if not claimed & actual and not (not actual and "PRICE" in claimed):
                said = " or ".join(sorted(actual)).lower() or "no stated purpose"
                want = " or ".join(sorted(claimed)).lower()
                problems.append(
                    ("SEM-05", label, f'"{stated}" is about {said} in the brief, not {want}.')
                )
        options.append((problems, (sid, q.start, q.end)))
    problems, span = min(options, key=lambda option: len(option[0]))
    if track:
        report.use([span], refused)
    for problem in problems:
        report.fail(*problem)


def _listed(claim: Quantity, ctx: _Context) -> Span | None:
    """ "Pages: Home, Services, Contact" states three pages without writing the number."""
    for sid, start, end in ctx.matches(_LIST):
        match = _LIST.match(ctx.analyses[sid].text, start, end)
        items = [i for i in re.split(r",|\band\b|&|\+", match["items"]) if i.strip()]
        if singular(match["unit"]) == claim.unit and len(items) == claim.low == claim.high > 1:
            return sid, start, end
    return None


def _check_description(proposal: ProposedRequirement, ctx: _Context, report: _Report) -> None:
    """Hard facts in the description need support too; ordinary paraphrase does not."""
    description = proposal.description
    if not description.strip():
        return
    for quantity in parse_quantities(description):
        _check_quantity(quantity, description, ctx, report, track=False)
    for name, pattern in TECHNOLOGIES.items():
        if pattern.search(description) and not ctx.matches(pattern):
            report.fail("SEM-02", name, f"The client did not mention {name} here.")

    _check_description_polarity(proposal, ctx, report)
    stems = _context_stems(ctx)
    restated = [
        match.span()
        for pattern in CONCEPTS.values()
        for match in pattern.finditer(description)
        if ctx.matches(pattern)
    ]
    words, missing = 0, []
    for match in _WORD.finditer(description):
        word = match.group().lower()
        if (
            _in(match.start(), restated)
            or word in STOPWORDS
            or word in GENERIC
            or len(word) < 3
            or word.isdigit()
        ):
            continue
        words += 1
        if _stem(word) not in stems and not _purposes_of(word):
            missing.append(word)
    for name, pattern in CONCEPTS.items():
        match = pattern.search(description)
        if (
            match
            and not _in(match.start(), restated)
            and not _stated_anywhere(pattern, ctx)
            and _stem(match.group().split()[0]) not in stems
        ):
            label = match.group()
            report.fail(
                "SEM-01", label, f"The quoted text does not mention {name.replace('_', ' ')}."
            )
    if len(missing) >= 4 and len(missing) > 0.6 * words:
        report.fail(
            "SEM-01",
            ", ".join(missing[:6]),
            "Most of the description goes beyond what the quoted text says.",
        )


def _check_description_polarity(
    proposal: ProposedRequirement, ctx: _Context, report: _Report
) -> None:
    """A description may not add what the client refused, nor refuse what they asked for."""
    own = analyse(proposal.description)
    for pattern in (*CONCEPTS.values(), *TECHNOLOGIES.values()):
        match = pattern.search(proposal.description)
        found = ctx.matches(pattern) if match else []
        if not found:
            continue
        refusals = [ctx.scope(span, "NEGATION") for span in found]
        if any(scope and scope.about_possession for scope in refusals):
            continue
        label = match.group()
        if own.scope_at(match.start(), "NEGATION"):
            if not any(refusals):
                message = f'The client did not rule out "{label}".'
                report.fail("SEM-03", label, message)
        elif proposal.excluded or _stated_anywhere(pattern, ctx):
            continue
        elif all(refusals):
            report.fail("SEM-03", refusals[0].cue, f'The client ruled out "{label}".')
        elif not own.scope_at(match.start(), "HEDGE"):
            hedge = next((s for s in (ctx.scope(f, "HEDGE") for f in found) if s), None)
            if hedge:
                message = f'The client did not firmly ask for "{label}".'
                report.fail("SEM-04", hedge.cue, message)


def _stated_anywhere(pattern: re.Pattern, ctx: _Context) -> bool:
    """Descriptions may refer to the rest of the brief, as long as the client meant it."""
    return any(
        not analysis.scopes_at(match.start())
        for analysis in ctx.analyses.values()
        for match in pattern.finditer(analysis.text)
    )


def _check_responsibility(proposal: ProposedRequirement, ctx: _Context, report: _Report) -> None:
    client = [
        s
        for s in ctx.matches(CLIENT_ACTS)
        if not (scope := ctx.scope(s, "NEGATION")) or scope.about_possession
    ]
    freelancer = ctx.matches(FREELANCER_ACTS)
    title = proposal.title
    claims_client = bool(_CLAIMS_CLIENT.search(title))
    claims_freelancer = bool(_CLAIMS_FREELANCER.search(title))
    field_client = proposal.responsibility == "client"
    field_freelancer = proposal.responsibility == "freelancer"

    if (claims_client and field_freelancer) or (claims_freelancer and field_client):
        report.fail("SEM-06", title, "The title and the responsible party disagree.")
        return
    says_client = claims_client or field_client
    says_freelancer = claims_freelancer or field_freelancer
    if proposal.kind in ("budget", "payment", "timeline") and not (client or freelancer):
        return  # paying and accepting dates is always the client's side
    if client and not freelancer and not says_client and not proposal.excluded:
        report.fail(
            "SEM-06",
            ctx.text(client[0]),
            "The client says they will do this themselves; it is not work for the freelancer.",
        )
    elif freelancer and not client and says_client:
        report.fail(
            "SEM-06", ctx.text(freelancer[0]), "The client expects the freelancer to do this."
        )
    elif says_client and not client and not _CLAIMS_STATE.search(title):
        if proposal.kind not in ("budget", "payment"):
            report.fail("SEM-06", title, "The client did not say they would do this.")
    elif client and freelancer and not (says_client or says_freelancer):
        report.fail("SEM-06", ctx.text(client[0]), "The text names both parties for this work.")


def _check_vagueness(proposal: ProposedRequirement, ctx: _Context, report: _Report) -> None:
    vague = VAGUE.search(proposal.title)
    if vague:
        report.fail(
            "SEM-07", vague.group(), f'"{vague.group()}" can mean different things to each side.'
        )
        return
    for sid, start, end in sorted(report.used):
        before = ctx.analyses[sid].text[max(0, start - 20) : start]
        quantity = VAGUE_QUANTITY.search(before)
        if quantity and not parse_quantities(proposal.title):
            trigger = quantity.group().strip()
            said = ctx.text((sid, start, end))
            report.fail("SEM-07", trigger, f'"{trigger} {said}" is not a number you can quote.')
            return


def _check_modality(proposal: ProposedRequirement, ctx: _Context, report: _Report) -> None:
    """Judge each supported word by its most favourable mention inside the quoted clauses."""
    states = bool(_CLAIMS_STATE.search(proposal.title))
    for spans in _by_wording(report.refused, ctx):
        _check_refusal(spans, states, ctx, report)
    if proposal.excluded:
        refusals = [ctx.scope(span, "NEGATION") for span in sorted(report.used)]
        if not any(scope and not scope.about_possession for scope in refusals):
            report.fail("SEM-03", proposal.title, "The client did not say they do not want this.")

    types = ("HEDGE",) if proposal.excluded else ("NEGATION", "HEDGE", "STATE")
    for spans in _by_wording(report.asserted, ctx):
        scopes = [ctx.scope(span, *types) for span in spans]
        if not all(scopes):
            continue
        scope = scopes[0]
        if scope.type == "NEGATION":
            report.fail("SEM-03", scope.cue, f'The client says the opposite: "{scope.cue}".')
        elif scope.type == "HEDGE":
            _fail_hedged(scope.cue, report)
        elif not states:
            report.fail("EV-05", scope.cue, "This describes what exists today, not what is wanted.")


def _by_wording(spans: Iterable[Span], ctx: _Context) -> list[list[Span]]:
    groups: dict[str, list[Span]] = {}
    for span in sorted(spans):
        groups.setdefault(ctx.text(span).lower(), []).append(span)
    return list(groups.values())


def _check_refusal(spans: list[Span], states: bool, ctx: _Context, report: _Report) -> None:
    """The title says "no" to this, so the client must have said no to it, and firmly."""
    refused = [
        span
        for span in spans
        if (scope := ctx.scope(span, "NEGATION")) and (states or not scope.about_possession)
    ]
    if not refused:
        said = ctx.text(spans[0])
        report.fail("SEM-03", said, f'The client did not say no to "{said}".')
        return
    hedges = [ctx.scope(span, "HEDGE") for span in refused]
    if all(hedges):
        _fail_hedged(hedges[0].cue, report)


def _fail_hedged(cue: str, report: _Report) -> None:
    why = (
        "The client is asking a question, not making a request."
        if cue == "?"
        else f'The client made this conditional or optional: "{_short(cue)}".'
    )
    report.fail("SEM-04", cue, why)
