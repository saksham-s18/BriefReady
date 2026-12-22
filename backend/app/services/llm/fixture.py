"""Fixture mode: works with no API key.

A bundled sample brief replays recorded proposals, which deliberately include typical model
mistakes so the firewall can be seen catching them. Any other text goes through a small
rule-based extractor that can only quote the client.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.schemas.proposals import ProposedRequirement
from app.services.llm.base import Extraction
from app.services.validation.firewall import CLIENT_ACTS, FREELANCER_ACTS, nearest_purpose
from app.services.validation.lexicon import CONCEPTS, GENERIC, STOPWORDS, TECHNOLOGIES
from app.services.validation.quantities import quantities_between
from app.services.validation.scopes import Analysis, Clause, analyse

MAX_PROPOSALS = 60
_TITLE_LIMIT = 200


@dataclass(frozen=True)
class Sample:
    id: str
    title: str
    project_type: str
    brief: str
    proposals: tuple[ProposedRequirement, ...]


def _load_samples() -> tuple[Sample, ...]:
    raw = json.loads(Path(__file__).with_name("samples.json").read_text(encoding="utf-8"))
    return tuple(
        Sample(
            **{**entry, "proposals": tuple(ProposedRequirement(**p) for p in entry["proposals"])}
        )
        for entry in raw
    )


SAMPLES = _load_samples()


class FixtureProvider:
    def extract(self, brief: str, project_type: str | None) -> Extraction:
        key = _normalise(brief)
        for sample in SAMPLES:
            if _normalise(sample.brief) == key:
                return Extraction(list(sample.proposals), source=f"sample:{sample.id}")
        return Extraction(extract_offline(brief), source="offline_rules")


def _normalise(text: str) -> str:
    return " ".join(text.split())


# ---- rule-based extraction ----------------------------------------------------------

_KINDS = {
    "logo": "deliverable",
    "brand_guidelines": "deliverable",
    "business_cards": "deliverable",
    "stationery": "deliverable",
    "packaging": "deliverable",
    "social_media": "deliverable",
    "signage": "deliverable",
    "copy": "content",
    "photos": "content",
    "support": "support",
}
_COUNTED = ("page", "concept", "revision", "language", "template", "screen", "role", "user")
_PURPOSE_KINDS = (
    ("TIMELINE", "timeline"),
    ("PRELIMINARY", "timeline"),
    ("BUDGET", "budget"),
    ("DEPOSIT", "payment"),
    ("BALANCE", "payment"),
    ("DISCOUNT", "payment"),
    ("PAYMENT", "payment"),
    ("SUPPORT", "support"),
)
_REQUEST = re.compile(
    r"\b(?:need|want|like|include|add|must have|should have|looking for|require)s?\s+"
    r"(?:to (?:have|see)\s+)?(?:an? |the |some )?(?P<what>[^,.;:!?\n]{3,80})",
    re.IGNORECASE,
)
# "Something modern, like Apple" and "our competitor uses Shopify" are references, not requests.
_REFERENCE = re.compile(
    r"\b(?:(?<!would )(?<!['’]d )(?<!we )(?<!i )(?<!also )like|similar to|inspired by|"
    r"competitors?|rivals?)\b",
    re.IGNORECASE,
)
_PRODUCT_WITH = re.compile(
    r"\b(?:web ?site|site|web ?app|app|platform|portal|store)\b[^,.;:!?\n]{0,60}?"
    r"\b(?:with|including|featuring)\s+(?P<what>[^.;:!?\n]{3,200})",
    re.IGNORECASE,
)
_LIST_BREAK = re.compile(r"\s*,\s*(?:and\s+)?|\s+and\s+", re.IGNORECASE)
_ARTICLE = re.compile(r"^(?:an?|the|some|our|my)\s+", re.IGNORECASE)
_PAGE_LIST = re.compile(r"\bpages?\s*(?::|\(|like|are)[^.;\n]*", re.IGNORECASE)
_SITE = re.compile(r"\s+(?:web)?site\b", re.IGNORECASE)


def extract_offline(text: str) -> list[ProposedRequirement]:
    analysis = analyse(text)
    found: dict[tuple, ProposedRequirement] = {}
    for clause in analysis.clauses:
        if analysis.scope_at(clause.start, "INJECTION"):
            continue
        quote = text[clause.start : clause.end].strip()
        responsible = _responsible(quote)
        for title, kind, position in _candidates(analysis, clause):
            title = title.strip(" .,;:!?-–—\n\t")[:_TITLE_LIMIT]
            if not title:
                continue
            scope = analysis.scope_at(position, "NEGATION")
            proposal = ProposedRequirement(
                title=title[0].upper() + title[1:],
                kind=kind,
                evidence_quotes=[quote],
                excluded=bool(scope and not scope.about_possession),
                responsibility=responsible,
            )
            found.setdefault((title.lower(), proposal.excluded), proposal)
            if len(found) == MAX_PROPOSALS:
                return list(found.values())
    return list(found.values())


def _candidates(analysis: Analysis, clause: Clause):
    """Yield (title, kind, position) for everything recognisable in one clause."""
    text = analysis.text
    whole = text[clause.start : clause.end]
    quantities = quantities_between(text, clause.start, clause.end)
    any_found = False

    for q in quantities:
        if q.kind not in ("money", "percent", "date", "duration") and q.unit not in _COUNTED:
            continue
        purposes = nearest_purpose(text, q, clause.start, clause.end)
        kind = next((kind for tag, kind in _PURPOSE_KINDS if tag in purposes), None)
        if kind and q.kind != "count":
            any_found = True
            yield whole, kind, q.start
        elif q.kind == "count" and q.unit in _COUNTED:
            any_found = True
            site = _SITE.match(text, q.end, clause.end)
            yield text[q.start : site.end() if site else q.end], "deliverable", q.start

    page_list = _PAGE_LIST.search(text, clause.start, clause.end)
    owned = CLIENT_ACTS.search(whole) or FREELANCER_ACTS.search(whole)
    concepts = {
        name: match
        for name, pattern in CONCEPTS.items()
        if (match := pattern.search(text, clause.start, clause.end))
        and not (page_list and page_list.start() < match.start() < page_list.end())
    }
    for name, match in concepts.items():
        any_found = True
        if not any(_inside(match, other) for other in concepts.values()):
            yield whole if owned else match.group(), _KINDS.get(name, "feature"), match.start()
    for pattern in TECHNOLOGIES.values():
        match = pattern.search(text, clause.start, clause.end)
        if match and not _REFERENCE.search(text, clause.start, match.start()):
            any_found = True
            yield match.group(), "technology", match.start()

    if any_found:
        return
    listed = _PRODUCT_WITH.search(whole)
    if listed and not _REFERENCE.search(whole):
        position = clause.start + listed.start("what")
        for part in _LIST_BREAK.split(listed["what"]):
            if _is_specific(name := _ARTICLE.sub("", part.strip())):
                yield name, "feature", position
        return
    for match in _REQUEST.finditer(whole):
        if _REFERENCE.search(whole, 0, match.start("what")):
            continue
        if _is_specific(match["what"]):
            yield match["what"], "other", clause.start + match.start("what")


def _is_specific(phrase: str) -> bool:
    words = re.findall(r"[^\W\d_]+", phrase.lower())
    return any(word not in GENERIC and word not in STOPWORDS for word in words)


def _inside(match: re.Match, other: re.Match) -> bool:
    """ "photo" inside "photo gallery" is not a separate thing."""
    contained = other.start() <= match.start() and match.end() <= other.end()
    return contained and match.span() != other.span()


def _responsible(quote: str) -> str:
    client, freelancer = CLIENT_ACTS.search(quote), FREELANCER_ACTS.search(quote)
    if bool(client) == bool(freelancer):
        return "unspecified"
    return "client" if client else "freelancer"
