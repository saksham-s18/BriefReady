"""Failure classes found by the first run on the unseen evaluation set, plus polarity.

Each case is reworded or generalised; the evaluation briefs themselves stay in evaluation/.
"""

import pytest

from tests.helpers import failed_rules, judge
from tests.test_contradictions import subjects


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("We need a blog.", "No blog"),
        ("We need online payments.", "Without online payments"),
        ("We need a shop and a blog.", "Shop, no blog"),
        ("We pay a 50% deposit.", "No 50% deposit"),
        ("Build it in WordPress.", "Not built in WordPress"),
        ("We don't have a logo.", "No logo"),
        ("Maybe we skip the blog.", "No blog"),
    ],
)
def test_a_title_cannot_refuse_what_the_client_did_not_refuse(text, title) -> None:
    assert judge(text, title).classification == "UNCLEAR"
    assert judge(text, title, excluded=True).classification == "UNCLEAR"


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("The public can search the catalogue without an account.", "Search without an account"),
        ("No passwords, each singer gets a personal link.", "Personal link, no passwords"),
        ("We need a shop but no blog.", "Shop, no blog"),
        ('Singers tap "coming" or "not coming".', "Singers tap coming or not coming"),
        ("The site must be ready no later than June 1.", "Ready no later than June 1"),
    ],
)
def test_a_title_may_repeat_the_clients_own_refusal(text, title) -> None:
    verdict = judge(text, title)
    assert verdict.classification == "CONFIRMED", verdict.findings


@pytest.mark.parametrize(
    ("text", "description"),
    [
        ("We need a shop but no blog.", "A shop with a blog."),
        ("We need a shop and a blog.", "A shop without a blog."),
        ("We need a shop and maybe a blog.", "A shop with a blog."),
        ("We need a shop, not on Shopify.", "A shop built on Shopify."),
    ],
)
def test_a_description_cannot_flip_or_firm_up_what_was_said(text, description) -> None:
    assert judge(text, "Shop", description=description).classification == "UNCLEAR"


@pytest.mark.parametrize(
    ("text", "title", "quote"),
    [
        ("GPS tracking by phone: no, too expensive", "GPS tracking", "GPS tracking by phone"),
        ("Booking inside the app: we decided against that.", "Booking", "Booking inside the app"),
        ("I was going to ask for a blog, but we dropped that idea.", "Blog", "ask for a blog"),
        ("I was going to ask for a blog.", "Blog", "a blog"),
        ("A blog was suggested by my cousin, nobody else wants it.", "Blog", "A blog"),
        ("Someone mentioned Squarespace but we have no opinion.", "Squarespace", "Squarespace"),
    ],
)
def test_a_short_quote_cannot_hide_a_dropped_or_second_hand_idea(text, title, quote) -> None:
    assert judge(text, title, quote).classification == "UNCLEAR"


@pytest.mark.parametrize(
    "text",
    [
        "The use of live chat is not permitted.",
        "Live chat is not allowed.",
        "Live chat: we've decided against that.",
        "Live chat: no, too expensive.",
    ],
)
def test_other_ways_to_refuse_confirm_the_exclusion(text) -> None:
    verdict = judge(text, "Live chat", excluded=True)
    assert verdict.classification == "CONFIRMED", verdict.findings


@pytest.mark.parametrize("title", ["Timeless logo", "Logo with a wow factor"])
def test_taste_words_are_not_measurable(title) -> None:
    assert "SEM-07" in failed_rules(judge("A timeless logo with a wow factor.", title))


@pytest.mark.parametrize(
    ("text", "title", "quote"),
    [
        ("Our in-house designer Nik will provide the layouts.", "Layouts", "provide the layouts"),
        ("Our marketing person Dana handles printing.", "Printing", "handles printing"),
        ("Dr. Hale will write the page texts.", "Page texts", "write the page texts"),
        ("She'll take the photos on her phone.", "Photos", "take the photos"),
    ],
)
def test_work_done_by_the_clients_people_is_not_the_freelancers(text, title, quote) -> None:
    verdict = judge(text, title, quote, responsibility="freelancer")
    assert "SEM-06" in failed_rules(verdict)
    assert judge(text, title, quote, responsibility="client").classification == "CONFIRMED"


def test_what_the_clients_product_does_is_still_work_for_the_freelancer() -> None:
    text = "Our new booking site should handle payments."
    assert judge(text, "Payments", responsibility="freelancer").classification == "CONFIRMED"


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("Max 2 rounds of corrections.", "Maximum 2 correction rounds"),
        ("Budget ¥1,200,000. Not more.", "Budget at most ¥1,200,000"),
        ("We've put aside €1,600.", "Budget of €1,600"),
    ],
)
def test_limits_and_budgets_in_other_words(text, title) -> None:
    verdict = judge(text, title)
    assert verdict.classification == "CONFIRMED", verdict.findings


def test_a_limit_in_the_next_sentence_is_not_dropped() -> None:
    assert "QTY-02" in failed_rules(judge("Budget $5,000. Not more.", "Budget of $5,000"))


@pytest.mark.parametrize(
    ("text", "subject"),
    [
        ("Total budget $4,000. We can't go over $3,200 for the whole thing.", "budget"),
        ("You'll write the page texts. Dr. Hale will write all the page texts.", "responsibility"),
        ("Please build it with Laravel. We are not accepting PHP any more.", "technology"),
        ("We pay 40% upfront. We never pay anything before delivery.", "payment_terms"),
    ],
)
def test_conflicts_worded_indirectly(text, subject) -> None:
    assert subjects(text) == [subject]


@pytest.mark.parametrize(
    "text",
    [
        "Login: phone number and PIN. Please no email login.",
        "We pay 40% upfront. We never pay the rest before delivery.",
        "We need a Laravel app. Our old PHP site goes away.",
        "The budget is $4,000. We can't go over 3 pages.",
        "We pay on delivery. We never pay before delivery.",
    ],
)
def test_related_statements_that_agree(text) -> None:
    assert subjects(text) == []


def test_each_chat_message_is_read_on_its_own() -> None:
    chat = (
        "[10:03] Ana: we need a logo, business cards and a template pack with 12 templates\n"
        "[10:05] Dev: how many logo options do you want to see?"
    )
    verdict = judge(chat, "12 templates", "a template pack with 12 templates")
    assert verdict.classification == "CONFIRMED", verdict.findings
