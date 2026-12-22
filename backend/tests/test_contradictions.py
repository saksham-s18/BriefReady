"""Genuine conflicts are found with both quotes; unrelated differences are left alone."""

import pytest

from app.services.validation.contradictions import find_contradictions
from app.services.validation.sources import Source
from tests.helpers import brief


def subjects(text: str) -> list[str]:
    return [c.subject for c in find_contradictions([brief(text)])]


@pytest.mark.parametrize(
    ("text", "subject"),
    [
        ("Our budget is $5,000. We can spend $3,000 at most.", "budget"),
        ("We need 5 pages. The site should have 8 pages.", "count"),
        ("Launch by March 15. It must be live by April 2.", "timeline"),
        ("We need it finished in 2 weeks. The deadline is 3 months.", "timeline"),
        ("We need online payments. We do not need payment integration.", "feature"),
        ("Build it in WordPress. It must be a Webflow site.", "technology"),
        ("Please build it in Shopify. We don't want Shopify.", "technology"),
        ("We will provide the photos. You will provide the photos.", "responsibility"),
        ("We pay a 50% deposit. The deposit is 30%.", "payment_terms"),
    ],
)
def test_conflicting_statements_are_found(text, subject) -> None:
    assert subjects(text) == [subject]


@pytest.mark.parametrize(
    "text",
    [
        "We need 5 pages. We sell 8 products.",
        "We need 5 pages. The shop shows 3 product pages.",
        "We need 5 pages, plus 2 extra pages for events.",
        "Design by March 1. Launch by March 15.",
        "Our budget is $5,000. Hosting costs $50 per month.",
        "Our budget is $5,000 and we pay a $1,000 deposit.",
        "We need a blog. A blog is optional for the French site.",
        "Our current site is on Wix. The new one must be built in WordPress.",
        "We need a logo. We don't have a logo yet.",
        "We pay 40% up front and 60% on completion.",
        "Budget is $5,000. The total budget is $5,000.",
        "We will provide the photos. You will write the copy.",
        "We need online payments. We don't need a blog.",
        "Budget €10,000 for phase one; phase two has its own budget of €7,000.",
    ],
)
def test_unrelated_differences_are_not_contradictions(text) -> None:
    assert subjects(text) == []


def test_both_quotes_are_preserved_with_an_explanation_and_a_question() -> None:
    text = "🎉 Our budget is $5,000. Actually the budget is $3,000."
    (found,) = find_contradictions([brief(text)])
    assert [s.quote for s in found.statements] == [
        "🎉 Our budget is $5,000.",
        "Actually the budget is $3,000.",
    ]
    units = text.encode("utf-16-le")
    for statement in found.statements:
        assert units[statement.start * 2 : statement.end * 2].decode("utf-16-le") == statement.quote
    assert "$5,000" in found.explanation and "$3,000" in found.explanation
    assert "$5,000" in found.question and "$3,000" in found.question


def test_conflict_between_the_brief_and_a_later_answer_is_found() -> None:
    answer = Source("answer-1", "CLIENT_RESPONSE", "We need eight pages.")
    (found,) = find_contradictions([brief("We need 5 pages."), answer])
    assert [s.source_id for s in found.statements] == ["brief", "answer-1"]


def test_an_upper_limit_phrased_as_a_refusal_can_conflict() -> None:
    assert subjects("Total budget is $5,000. We can't spend more than $3,500.") == ["budget"]
    assert subjects("Give us 4 logo concepts. Don't show us more than 2 logo concepts.") == [
        "count"
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Tenants can message the owner. There must be no messaging between them.", ["feature"]),
        ("We need 3 user roles. Each of the 4 user roles has a home screen.", ["count"]),
        ("Budget is €11,000. We have been granted only €8,000 in total.", ["budget"]),
        ("Deadline poster: 3 May. Deadline social templates: 17 May.", []),
        ("The prototype is due by 15 May. The deadline is 30 June.", []),
    ],
)
def test_regressions_from_the_first_evaluation(text, expected) -> None:
    assert subjects(text) == expected
