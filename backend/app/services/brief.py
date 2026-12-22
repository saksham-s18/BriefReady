"""The evidence-gated compiler: the only code that may call something agreed.

It re-checks everything it relies on instead of trusting earlier steps, and it writes the
confirmed section from the client's quotes, never from model-written descriptions.
"""

import re

from app.schemas.analysis import Analysis, Brief, BriefEntry, Item, OpenEntry

_MARKDOWN = re.compile(r"([\\`*_{}\[\]<>#|!~])")
_KIND_ORDER = [
    "deliverable",
    "feature",
    "content",
    "technology",
    "timeline",
    "budget",
    "payment",
    "support",
    "other",
]  # noqa: SIM905


def compile_brief(analysis: Analysis) -> Brief:
    texts = {s.id: s.text.encode("utf-16-le") for s in analysis.sources}
    items = sorted(analysis.items, key=lambda i: _KIND_ORDER.index(i.kind))
    agreed = [i for i in items if _is_agreed(i, texts)]
    agreed_ids = {i.id for i in agreed}
    brief = Brief(
        analysis_id=analysis.analysis_id,
        is_final=analysis.readiness.state == "READY_FOR_CONFIRMED_SCOPING",
        readiness=analysis.readiness,
        confirmed=[BriefEntry(**_entry(i)) for i in agreed if not i.excluded],
        excluded=[BriefEntry(**_entry(i)) for i in agreed if i.excluded],
        to_be_confirmed=[
            OpenEntry(**_entry(i), reason=_reason(i), notes=i.validation_notes)
            for i in items
            if i.id not in agreed_ids and i.review.status != "REJECTED"
        ],
        contradictions=analysis.contradictions,
        open_questions=analysis.questions,
        markdown="",
    )
    return brief.model_copy(update={"markdown": _markdown(brief)})


def _is_agreed(item: Item, texts: dict[str, bytes]) -> bool:
    return (
        item.classification == "CONFIRMED"
        and item.review.status == "APPROVED"
        and not item.findings
        and item.source_type in ("CLIENT_QUOTE", "CLIENT_RESPONSE")
        and bool(item.evidence)
        and all(
            texts[e.source_id][e.start * 2 : e.end * 2].decode("utf-16-le") == e.quote
            for e in item.evidence
        )
    )


def _entry(item: Item) -> dict:
    return {"item_id": item.id} | {
        name: getattr(item, name) for name in BriefEntry.model_fields if name != "item_id"
    }


def _reason(item: Item) -> str:
    if item.classification == "UNCLEAR":
        return "unclear"
    return "needs_revision" if item.review.status == "NEEDS_REVISION" else "awaiting_review"


# ---- markdown -----------------------------------------------------------------------


def _text(value: str) -> str:
    """One line of client or model text with no active markup, links or HTML."""
    value = _MARKDOWN.sub(r"\\\1", " ".join(value.split()))
    return value.replace("\\<", "&lt;").replace("\\>", "&gt;").replace("://", ":&#47;&#47;")


def _line(entry: BriefEntry) -> str:
    name = f"{entry.topic}: {entry.title}" if entry.topic else entry.title
    who = " (client provides)" if entry.responsibility == "client" else ""
    return f"- **{_text(name)}**{who}"


def _quotes(entry: BriefEntry) -> list[str]:
    label = "Client answer, reported by you" if entry.source_type == "CLIENT_RESPONSE" else "Client"
    return [f'  - {label}: "{_text(e.quote)}"' for e in entry.evidence]


def _markdown(brief: Brief) -> str:
    lines = ["# Project brief", ""]
    if not brief.is_final:
        lines += ["> **Draft.** Open points remain. Do not treat this as an agreed scope.", ""]
    lines += [f"**Readiness:** {brief.readiness.summary}", "", "## Confirmed by the client", ""]
    lines += [x for e in brief.confirmed for x in (_line(e), *_quotes(e))] or ["Nothing yet."]
    if brief.excluded:
        lines += ["", "## Not included", ""]
        lines += [x for e in brief.excluded for x in (_line(e), *_quotes(e))]
    if brief.to_be_confirmed:
        lines += ["", "## To be confirmed", ""]
        for entry in brief.to_be_confirmed:
            lines += [_line(entry), *_quotes(entry)]
            notes = entry.notes or [
                "Marked for revision."
                if entry.reason == "needs_revision"
                else "Supported by the client's words, waiting for your approval."
            ]
            lines += [f"  - {_text(note)}" for note in notes]
    if brief.contradictions:
        lines += ["", "## Contradictions", ""]
        for conflict in brief.contradictions:
            lines.append(f"- {_text(conflict.explanation)}")
            lines += [f'  - "{_text(s.quote)}"' for s in conflict.statements]
    if brief.open_questions:
        lines += ["", "## Questions for the client", ""]
        lines += [f"{q.rank}. {_text(q.text)}" for q in brief.open_questions]
    return "\n".join(lines) + "\n"
