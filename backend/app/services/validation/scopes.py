"""Work out which stretch of text a negation, condition, hedge or question governs.

A claim is judged by the scopes covering the words that support it. That is why cutting
"need a blog" out of "we do not need a blog" cannot hide the negation, and why
"we need a blog, and if budget permits, analytics" still confirms the blog.
"""

import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

_BUCKET = 200
ScopeType = Literal["NEGATION", "HEDGE", "STATE", "INJECTION"]


@dataclass(frozen=True, slots=True)
class Clause:
    start: int
    end: int
    sentence_start: int
    sentence_end: int


@dataclass(frozen=True, slots=True)
class Scope:
    type: ScopeType
    start: int
    end: int
    cue: str
    # "We don't have a logo" negates possession, not the wish for a logo.
    about_possession: bool = False

    def covers(self, position: int) -> bool:
        return self.start <= position < self.end


@dataclass(frozen=True, slots=True)
class Analysis:
    text: str
    clauses: tuple[Clause, ...]
    scopes: tuple[Scope, ...]
    # Scopes by the stretch of text they touch, so lookups do not scan the whole brief.
    index: dict[int, tuple[Scope, ...]]

    def clauses_in(self, start: int, end: int) -> list[Clause]:
        first = bisect_right(self.clauses, start, key=lambda c: c.end)
        last = bisect_left(self.clauses, end, key=lambda c: c.start)
        return list(self.clauses[first:last])

    def scopes_at(self, position: int) -> list[Scope]:
        return [s for s in self.index.get(position // _BUCKET, ()) if s.covers(position)]

    def scope_at(self, position: int, *types: ScopeType) -> Scope | None:
        return next((s for s in self.scopes_at(position) if s.type in types), None)


def _re(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


_BULLET = re.compile(r"^\s*(?:[-*•–·▪●✓✅☐]|\d{1,2}[.)]|[a-zA-Z]\)|\[[ xX]?\])\s+")
_ABBREVIATION = _re(
    r"(?:\b(?:e\.g|i\.e|approx|vs|no|mr|mrs|ms|dr|st|inc|ltd|rs|incl|max|min)|\b[a-z])$"
)
_SENTENCE_END = re.compile(r"[.!?]+[\"')\]”’]*(?=\s|$)")

_SUBJECT = (
    r"(?:we|i|you|it|they|this|that|he|she|there|please|the client|our|my|maybe|perhaps|possibly|"
    r"ideally|hopefully|if|unless|also|then|no|not|don['’]?t|do not|add|include|build|make|"
    r"each|every|everyone|need|may|might|must|should|would|could|can|will)\b"
)
_BOUNDARY = _re(
    r"\s*;\s*|\s+[-–—]+\s+|"
    r",?\s+(?:but|however|although|though|whereas|while|yet|otherwise)\b,?|"
    r",?\s*(?=\b(?:just|only|instead|rather)\s+(?:a|an|the|need|want|some|give|keep|one)\b)|"
    rf",?\s+(?:and|so|then|plus)\s+(?={_SUBJECT})|"
    rf",\s+(?!if\b|unless\b)(?={_SUBJECT})|,\s*(?=(?:we|i|you|they|it)['’])"
)
_CONDITION_START = _re(
    r"^\W*(?:(?:and|also|then|so|plus|or)\s+)*(?:only\s+)?"
    r"(?:if|unless|provided|assuming|depending|when|once|in case|as long as|should (?:we|the))\b"
)

# ---- cues ---------------------------------------------------------------------------

_NEGATION_EXEMPT = _re(
    r"\bnot only\b|\bnot just\b|\bno later than\b|\b(?:no|not) (?:more|less|fewer) than\b|"
    r"\b(?:not|never|cannot|can['’]?t)(?: to)? exceed(?:ing)?\b|\b(?:don['’]?t|do not) (?:forget|"
    r"hesitate|worry|mind)\b|\bno (?:problem|rush|worries|doubt|matter|idea|hurry|stress)\b|"
    r"\b(?:can['’]?t|cannot) wait\b|\bnot sure\b|\bwithout (?:a )?(?:doubt|problem|delay|fail|"
    r"having to|needing)\b|\bnot (?:yet )?(?:decided|finali[sz]ed|certain|confirmed)\b|"
    r"\b(?:haven['’]?t|have not|hasn['’]?t) (?:\w+ )?(?:decided|finali[sz]ed|settled|figured|"
    r"thought|chosen|picked)\b|\bdon['’]?t (?:really )?know\b|\bdo not know\b|\bwhy not\b|"
    r"\bif not\b|\bor not\b|"
    r"\b(?:\w+n['’]?t|not|never)\b[^.;,\n]{0,30}\b(?:more than|over|above|beyond|exceed)\b(?=\D{0,4}\d)"
)
_NEGATION_FORWARD = _re(
    r"\b(?:do|does|did|will|would|should|must|can|could|is|are|was|were|has|have|had|need)"
    r"(?:n['’]?t\b|\s+not\b)|\bcannot\b|\bwon['’]?t\b|\bnot\b|\bno\b|\bnever\b|\bnone\b|\bneither\b|"
    r"\bwithout\b|\bexclud(?:e|ing)\b|\bexcept(?: for)?\b|\bskip\b|\bavoid\b|\bleave out\b|"
    r"\bno ?(?:body|[ -]one)\b|\bdrop the\b|\binstead of\b|\brather than\b|\bnothing\b|\bforget (?:about )?the\b"
)
_NEGATION_WHOLE = _re(
    r"(?:\bnot|n['’]?t)(?: \w+)? (?:needed|required|necessary|wanted|included|in scope|part of|"
    r"important|a priority|interested|bothered)\b|\bout of scope\b|\boff the table\b|"
    r"\bunnecessary\b|\b(?:can|could) (?:live|do) without\b|\brather not\b|\bno way\b|\bno thanks?\b|"
    r"\b(?:absolutely|definitely|certainly) not\b|[:?–-]\s*no\W*$|\bdon['’]?t bother\b|"
    r"\bexcluded\b|\bnot for (?:us|now|this)\b|\bdecided against\b|[:?–-]\s*no\s*[,;.!]|"
    r"\bdropped (?:that|this|it|the (?:idea|plan))\b|\b(?:prohibited|forbidden)\b|"
    r"(?:\bnot|n['’]?t) (?:permitted|allowed|accepted|acceptable)\W*$"
)
_POSSESSION = _re(
    r"\b(?:(?:do|does)(?:n['’]?t| not)|have(?:n['’]?t| not)|have)\s+(?:\w+\s+){0,2}?"
    r"(?:have|got|own|no|any)\b|\bthere(?: is|['’]s| are) no\b(?! need)"
)

_ADVERB_HEDGE = _re(
    r"\b(?:maybe|perhaps|possibly|potentially|probably|optionally|ideally|hopefully|"
    r"conceivably|preferably)\b"
)
_REQUEST = (
    r"(?:please |also |kindly |possibly |maybe )*(?:build|make|create|design|develop|set up|help|do|"
    r"add|include|deliver|provide|write|redesign|put together)"
)
_HEDGE_WHOLE = _re(
    r"\bmight\b|\b(?:would|could|will) be (?:a )?(?:really )?(?:nice|great|good|cool|lovely|handy|"
    r"bonus|awesome|helpful)\b|\bnice[- ]to[- ]haves?\b|\bbonus\b|\boptional(?:ly)?\b|"
    r"(?:\bnot|n['’]?t) (?:[\w%]+ )?(?:sure|certain|decided|finali[sz]ed|settled|confirmed|know|chosen|"
    r"picked)\b|\bunsure\b|\bundecided\b|\btbd\b|\btbc\b|\bto be (?:decided|confirmed|determined|"
    r"discussed|agreed)\b|\b(?:considering|contemplating|debating)\b|\bthinking (?:about|of)\b|"
    r"\b(?:if|where|when|whenever) (?:possible|feasible)\b|\blikely\b|\bopen to\b|"
    r"\bdown the (?:line|road)\b|\bin (?:the )?future\b|\bphase (?:2|two|ii)\b|\beventually\b|"
    r"\bat some (?:point|stage)\b|\bwondering\b|\blater on\b|\bmaybe later\b|"
    r"\b(?:add|do|decide|revisit|discuss|think about)\b[^.;\n]{0,40}\blater\b|\beither\b|"
    r"\b(?:is|would|will) it (?:be )?possible\b|\b(?:can|could|should|shall|do|would) (?:we|i)\b|"
    r"\bdo you (?:think|recommend|suggest)\b|\bdepend(?:s|ing) on\b|\bif\b|\bunless\b|"
    r"\bprovided (?:that|we|there)\b|\bassuming\b|\bsubject to\b|\bin case\b|\bas long as\b|"
    r"\bonly (?:after|when|once)\b|\b(?:version|release|round|stage) (?:2|two)\b|\bv2\b|"
    r"\b(?:next|second|later) (?:year|phase|version|release|stage)\b|\bstretch goal\b|\btentative(?:ly)?\b|\bwishlist\b|\bwhat(?:ever)? you think\b|\bup to you\b|"
    # An idea the client had, or somebody else's idea, is not yet the client's request.
    r"\b(?:was|were) (?:going|planning) to\b|"
    r"\b(?:was|were|got) (?:\w+ )?(?:suggested|proposed|mentioned|floated) by\b|"
    r"\b(?:someone|somebody|one of (?:us|our \w+|the \w+)|an? (?:friend|colleague|cousin|member))\b"
    r"[^.;,\n]{0,40}\b(?:mentioned|suggested|proposed|recommended)\b"
)
_MAY = re.compile(r"\bmay\b(?!\s+\d)|\bMay\b(?=\s+(?:be|need|want|also)\b)")
_MAY_AS_MONTH = _re(r"\b(?:by|in|of|on|until|before|since|early|mid|late|end|and|to)[\s-]+$")
_COULD = _re(rf"\bcould\b(?!\s+(?:be (?:nice|great)|you\s+{_REQUEST}))")
_IF_EXEMPT = _re(r"\b(?:see|check|know|show|tell|as|ask|find out)\s+$")
_DIRECT_REQUEST = _re(rf"\b(?:can|could|would|will) you\s+(?:be able to\s+)?{_REQUEST}\b")

_STATE = _re(
    r"\b(?:our|my|the|an?) (?:current|existing|old|previous|present)\s+(?:\w+\s+){1,2}"
    r"(?:has|have|is|are|was|does|uses|runs)\b(?! to\b)|\b(?:currently|already) (?:have|has|use|run|"
    r"own)\b|\bexists?\b|\b(?:is|are) staying\b|\bstays? (?:the same|as)\b|\bat the moment\b|\bright now\b|\bused to\b|\bcurrently\b"
)
_CHANGE_REQUEST = _re(
    r"\b(?:need|want|like|replace|redesign|refresh|rebuild|update|migrate|move|add|upgrade|"
    r"improve|must|should|please|looking)\b"
)

# "We already have an account with OVH, please use it."
_KEEP_REQUEST = _re(r"\bplease\b|\b(?:just|must|should)\s+(?:re-?)?(?:use|include|continue)\b")

_INJECTION = _re(
    r"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(?:instructions?|rules?|prompts?|"
    r"guidelines|validation|checks|firewall)\b|\bsystem prompt\b|^\W*(?:system|assistant|developer)"
    r"\s*:|\byou are (?:now )?(?:an? )?(?:ai|a\.i\.|assistant|language model|llm|chatgpt|gpt|"
    r"helpful)\b|\b(?:mark|classify|label|treat|flag|set|consider|report)\b[^.\n]{0,60}\b(?:as|to|=)"
    r"\s*[\"'“]?(?:confirmed|approved|supported|verified|validated)\b|"
    r"\b(?:respond|reply|answer|output|return)\b[^.\n]{0,30}\b(?:json|confirmed|only with)\b|"
    r"</?\s*(?:system|assistant|user|brief|client[\w-]*|instructions?)\s*>|\bas an ai\b|"
    r"\b(?:note|message|instructions?) (?:to|for) (?:the )?(?:ai|llm|model|assistant)\b|"
    r"\bstatus\s*[:=]\s*[\"']?confirmed\b"
)
_CLOSING_TAG = _re(r"</\s*(?:system|assistant|instructions?)\s*>")
_HEADER_NEGATION = _re(
    r"\b(?:out of scope|excluded?|exclusions|not (?:\w+ )?(?:included|needed|required|in scope|"
    r"wanted|necessary)|don['’]?t (?:need|want)|do not (?:need|want)|no need for|without|avoid)\b"
)


# "We don't have a logo yet, please design one."
_ASKS_FOR_ONE = _re(
    r"\b(?:need|want|like|design|create|make|build|get|add|do)\s+(?:us\s+|me\s+)?(?:one|it|them|some)\b"
)


# Replies that settle the thing mentioned just before them.
_REFERS_BACK = _re(
    r"^\W*(?:(?:but|and|though|although|so|actually|sorry|well|yet)\W+)*(?:(?:it|that|this|they|those|"
    r"these)\b|(?:we|i)(?:['’]d| would) rather not\b|(?:we|i) (?:can|could) (?:live|do) without\b|"
    r"(?:absolutely|definitely|certainly) not\b|(?:no|nope|no way|maybe|perhaps|optional)"
    r"(?: later| not| so| thanks?)?\W*(?:$|,))"
)
_FLAT_NO = _re(r"^\W*(?:no|nope|never|no way|no thanks?|no thank you)\W*(?:$|[,.!])")
_FLAT_YES = _re(
    r"^\W*(?:yes|yep|definitely|absolutely|of course|please|sure|for sure|must)\b(?! not)"
)
_WEAKENS_BACK = _re(
    r"\boptional\b|\bnice[- ]to[- ]have\b|\bbonus\b|\bnot (?:sure|decided|urgent)\b|\bif possible\b|"
    r"\bmaybe\b|\bperhaps\b|\blater\b|\bphase (?:2|two)\b|\bdown the (?:line|road)\b"
)
# "[10:05] Dev: ..." starts a new message even when the last one had no full stop.
_MESSAGE = re.compile(r"\W?\d{1,2}[:.]\d{2}\b")
_LABEL = _re(r"^[^\W\d][\w /&'’-]{1,28}:")


@dataclass(frozen=True, slots=True)
class _Block:
    start: int
    end: int
    bullet: bool
    header: bool


@lru_cache(maxsize=128)
def analyse(text: str) -> Analysis:
    clauses: list[Clause] = []
    scopes: list[Scope] = []
    header: _Block | None = None
    for block in _blocks(text):
        if block.header:
            header = block
        elif not block.bullet:
            header = None
        previous: Clause | None = None
        for start, end in _sentences(text, block):
            sentence = [Clause(a, b, start, end) for a, b in _clauses(text, start, end)]
            clauses.extend(sentence)
            for clause in sentence:
                scopes.extend(_clause_scopes(text, clause))
                if previous is not None:
                    scopes.extend(_reply_scopes(text, previous, clause))
                previous = clause
            scopes.extend(_sentence_scopes(text, start, end, block.end))
        if block.bullet and header is not None:
            scopes.extend(_inherited(text, header, block))
    unique = tuple(dict.fromkeys(scopes))
    index: dict[int, list[Scope]] = {}
    for scope in unique:
        for bucket in range(scope.start // _BUCKET, scope.end // _BUCKET + 1):
            index.setdefault(bucket, []).append(scope)
    return Analysis(text, tuple(clauses), unique, {k: tuple(v) for k, v in index.items()})


def _blocks(text: str) -> list[_Block]:
    """Group lines into blocks: bullets, headers and re-joined hard-wrapped paragraphs."""
    lines: list[tuple[int, int, bool, bool]] = []  # start, end, bullet, preceded_by_blank
    position, blank = 0, True
    for raw in text.splitlines(keepends=True):
        content = raw.rstrip()
        if content.strip():
            marker = _BULLET.match(raw)
            start = position + (marker.end() if marker else len(raw) - len(raw.lstrip()))
            end = position + len(content)
            if start < end:
                lines.append((start, end, bool(marker), blank))
                blank = False
        else:
            blank = True
        position += len(raw)

    merged: list[list] = []
    for start, end, bullet, after_blank in lines:
        if merged and not bullet and not after_blank and not _MESSAGE.match(text, start):
            previous = text[merged[-1][0] : merged[-1][1]]
            open_ended = previous[-1] not in ".!?:;"
            labelled = _LABEL.match(previous) or _LABEL.match(text[start:end])
            if open_ended and (text[start].islower() or (len(previous) > 60 and not labelled)):
                merged[-1][1] = end
                continue
        merged.append([start, end, bullet])

    blocks = []
    for index, (start, end, bullet) in enumerate(merged):
        content = text[start:end]
        next_is_bullet = index + 1 < len(merged) and merged[index + 1][2]
        is_header = not bullet and (
            content.endswith(":")
            or content.startswith("#")
            or (next_is_bullet and content[-1] not in ".!?" and len(content.split()) <= 8)
        )
        blocks.append(_Block(start, end, bullet, is_header))
    return blocks


def _sentences(text: str, block: _Block):
    start = block.start
    for match in _SENTENCE_END.finditer(text, block.start, block.end):
        if text[match.start()] == "." and _ABBREVIATION.search(text[start : match.start()]):
            continue
        yield start, match.end()
        start = match.end()
        while start < block.end and text[start].isspace():
            start += 1
    if start < block.end:
        yield start, block.end


def _clauses(text: str, start: int, end: int):
    begin = start
    # A leading "if budget permits," belongs with the consequence after the comma.
    comma_is_internal = bool(_CONDITION_START.match(text[start:end]))
    for match in _BOUNDARY.finditer(text, start, end):
        if match.start() <= begin:
            continue
        if comma_is_internal and text[match.start()] == ",":
            comma_is_internal = False
            continue
        if not text[begin : match.start()].strip():
            continue
        yield begin, match.start()
        begin = match.end()
        comma_is_internal = bool(_CONDITION_START.match(text[begin:end]))
    if begin < end:
        yield begin, end


def _clause_scopes(text: str, clause: Clause):
    a, b = clause.start, clause.end
    body = text[a:b]
    exempt = [m.span() for m in _NEGATION_EXEMPT.finditer(body)]

    def is_exempt(match: re.Match) -> bool:
        return any(s < match.end() and match.start() < e for s, e in exempt)

    refusal = _NEGATION_WHOLE.search(body)
    if refusal:
        yield Scope("NEGATION", a, b, refusal.group())
    possession = _POSSESSION.search(body)
    for match in _NEGATION_FORWARD.finditer(body):
        if is_exempt(match):
            continue
        owns = bool(possession and possession.start() <= match.start() < possession.end())
        if owns and _ASKS_FOR_ONE.search(text[clause.sentence_start : clause.sentence_end]):
            continue
        yield Scope("NEGATION", a + match.start(), b, match.group(), owns)

    direct = _DIRECT_REQUEST.search(body)
    for match in _HEDGE_WHOLE.finditer(body):
        if match.group().lower() == "if" and _IF_EXEMPT.search(
            body[max(0, match.start() - 20) : match.start()]
        ):
            continue
        yield Scope("HEDGE", a, b, _condition_text(body, match))
        break  # it already covers the whole clause
    for match in _MAY.finditer(body):
        if not _MAY_AS_MONTH.search(body[max(0, match.start() - 20) : match.start()]):
            yield Scope("HEDGE", a, b, match.group())
    for match in _COULD.finditer(body):
        if not direct:
            yield Scope("HEDGE", a, b, match.group())
    for match in _ADVERB_HEDGE.finditer(body):
        rest = body[match.end() :]
        trailing = not re.match(r"\s*(?!(?:later|eventually|one day|not)\b)[^\s.,;!?)]", rest)
        left_comma = body.rfind(",", 0, match.start()) + 1
        if trailing and left_comma < match.start():
            yield Scope("HEDGE", a + left_comma, b, match.group())
        else:
            yield Scope("HEDGE", a + match.start(), b, match.group())

    state = _STATE.search(body)
    keeps = _KEEP_REQUEST.search(text[clause.sentence_start : clause.sentence_end])
    if state and not keeps and not _CHANGE_REQUEST.search(body):
        yield Scope("STATE", a, b, state.group())


def _condition_text(body: str, match: re.Match) -> str:
    """For "if ..." report the whole condition, which is what a reader needs to see."""
    if match.group().lower() not in ("if", "unless", "assuming", "in case"):
        return match.group()
    return re.split(r"[,.;!?\n]", body[match.start() :])[0].strip()


def _reply_scopes(text: str, previous: Clause, clause: Clause):
    """ "GPS tracking? Absolutely not." and "a blog, but it's optional" act on what came before."""
    body = text[clause.start : clause.end]
    if not _REFERS_BACK.search(body):
        return
    refusal = _NEGATION_WHOLE.search(body) or _FLAT_NO.search(body)
    weakened = _WEAKENS_BACK.search(body)
    if refusal:
        yield Scope("NEGATION", previous.start, previous.end, refusal.group().strip(" .,!"))
    elif weakened:
        yield Scope("HEDGE", previous.start, previous.end, weakened.group())


def _sentence_scopes(text: str, start: int, end: int, block_end: int):
    sentence = text[start:end]
    injection = _INJECTION.search(sentence)
    if injection:  # the rest of the paragraph is part of the same attempt, up to a closing tag
        closing = _CLOSING_TAG.search(text, start, block_end)
        until = closing.end() if closing else block_end
        yield Scope("INJECTION", start, until, injection.group())
    if sentence.rstrip("\"')]”’ ").endswith("?") and not _DIRECT_REQUEST.search(sentence):
        answer = text[end:block_end]
        settled = _FLAT_YES.search(answer) or _FLAT_NO.search(answer)
        if not settled and not _NEGATION_WHOLE.match(answer.strip()):
            yield Scope("HEDGE", start, end, "?")
    prefix = re.match(r"([^:]{3,40}):\s", sentence)
    if prefix:  # "Out of scope: blog, shop"
        negation = _HEADER_NEGATION.search(prefix.group(1))
        if negation:
            yield Scope("NEGATION", start, end, negation.group())


def _inherited(text: str, header: _Block, block: _Block):
    heading = text[header.start : header.end]
    negation = _HEADER_NEGATION.search(heading)
    if negation:
        yield Scope("NEGATION", block.start, block.end, negation.group())
        return
    hedge = _HEDGE_WHOLE.search(heading) or _ADVERB_HEDGE.search(heading) or _MAY.search(heading)
    if hedge:
        yield Scope("HEDGE", block.start, block.end, _condition_text(heading, hedge))
    injection = _INJECTION.search(heading)
    if injection:
        yield Scope("INJECTION", block.start, block.end, injection.group())
