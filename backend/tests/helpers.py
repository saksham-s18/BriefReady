"""Shared builders for engine tests. Test-only code; nothing in app/ imports this."""

from app.schemas.proposals import ProposedRequirement
from app.services.validation.firewall import Verdict, evaluate
from app.services.validation.sources import Source


def brief(text: str) -> Source:
    return Source(id="brief", type="CLIENT_QUOTE", text=text)


def propose(title: str, *quotes: str, **kwargs) -> ProposedRequirement:
    return ProposedRequirement(
        title=title,
        description=kwargs.pop("description", ""),
        evidence_quotes=list(quotes),
        **kwargs,
    )


def judge(text: str, title: str, *quotes: str, **kwargs) -> Verdict:
    """Evaluate one proposal. With no quotes given, the whole text is quoted."""
    return evaluate(propose(title, *(quotes or (text,)), **kwargs), [brief(text)])


def failed_rules(verdict: Verdict) -> set[str]:
    return {finding.rule_id for finding in verdict.findings}
