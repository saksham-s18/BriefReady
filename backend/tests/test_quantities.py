import pytest

from app.services.validation.quantities import parse_quantities


def one(text: str):
    found = parse_quantities(text)
    assert len(found) == 1, found
    return found[0]


@pytest.mark.parametrize(
    ("text", "kind", "unit", "low", "high"),
    [
        ("$5,000", "money", "$", 5000, 5000),
        ("5000 EUR", "money", "EUR", 5000, 5000),
        ("€1.5k", "money", "EUR", 1500, 1500),
        ("₹2 lakh", "money", "INR", 200000, 200000),
        ("Rs. 40,000", "money", "INR", 40000, 40000),
        ("$2k-3k", "money", "$", 2000, 3000),
        ("$2,000 to $3,000", "money", "$", 2000, 3000),
        ("-$200", "money", "$", -200, -200),
        ("50%", "percent", "%", 50, 50),
        ("50 percent", "percent", "%", 50, 50),
        ("6 weeks", "duration", "day", 42, 42),
        ("6 wks", "duration", "day", 42, 42),
        ("six-week", "duration", "day", 42, 42),
        ("48 hrs", "duration", "hour", 48, 48),
        ("eight pages", "count", "page", 8, 8),
        ("5-page", "count", "page", 5, 5),
        ("5 product pages", "count", "page", 5, 5),
        ("4-6 pages", "count", "page", 4, 6),
        ("300 dpi", "measure", "dpi", 300, 300),
        ("2.5 MB", "measure", "mb", 2.5, 2.5),
    ],
)
def test_parses_value_and_unit(text, kind, unit, low, high) -> None:
    quantity = one(text)
    assert (quantity.kind, quantity.unit) == (kind, unit)
    assert (quantity.low, quantity.high) == (low, high)


@pytest.mark.parametrize(
    ("text", "bound", "approx"),
    [
        ("up to 10 pages", "max", False),
        ("at least 10 pages", "min", False),
        ("no more than $500", "max", False),
        ("10+ pages", "min", False),
        ("around 10 pages", None, True),
        ("~10 pages", None, True),
        ("10 pages or so", None, True),
        ("10 pages max", "max", False),
        ("exactly 10 pages", None, False),
    ],
)
def test_parses_bounds_and_approximation(text, bound, approx) -> None:
    assert (one(text).bound, one(text).approx) == (bound, approx)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("March 15", (None, 3, 15)),
        ("15th March 2027", (2027, 3, 15)),
        ("2027-03-15", (2027, 3, 15)),
        ("Mar 15, 2027", (2027, 3, 15)),
        ("25/03/2027", (2027, 3, 25)),
        ("the end of May", (None, 5, "end")),
    ],
)
def test_parses_dates(text, value) -> None:
    quantity = one(text)
    assert (quantity.kind, quantity.date) == ("date", value)


def test_ambiguous_numeric_date_is_not_guessed() -> None:
    assert one("03/04/2027").date == ("ambiguous", "03/04/2027")


def test_cadence_is_kept_with_the_amount() -> None:
    assert one("$50 per month").cadence == "month"
    assert one("$50/mo").cadence == "month"
    assert one("$40 an hour").cadence == "hour"
    assert one("a one-time fee of $50").cadence == "once"
    assert one("$50").cadence is None


def test_the_verb_may_is_not_a_date() -> None:
    assert parse_quantities("we may need it") == []


def test_neighbouring_quantities_are_all_found() -> None:
    found = parse_quantities("three logo concepts and two rounds of revisions")
    assert [(q.low, q.unit) for q in found] == [(3, "concept"), (2, "revision")]


def test_and_joins_two_amounts_unless_between() -> None:
    assert [q.low for q in parse_quantities("$500 and $700")] == [500, 700]
    assert [(q.low, q.high) for q in parse_quantities("between $2k and $3k")] == [(2000, 3000)]
