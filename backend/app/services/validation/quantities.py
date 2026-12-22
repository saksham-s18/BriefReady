"""Parse amounts, counts, durations, measurements and dates out of English text."""

import re
from bisect import bisect_left
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Literal

from app.services.validation.text import word_list

Kind = Literal["money", "percent", "duration", "count", "measure", "date", "number"]
Bound = Literal["min", "max"]

_WORDS = {
    word: value
    for value, word in enumerate(
        word_list(
            """
    one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen
    sixteen seventeen eighteen nineteen twenty
    """
        ),
        start=1,
    )
} | {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90, "hundred": 100, "dozen": 12}

# Thousands separators: comma (including Indian grouping) and non-breaking or thin spaces.
# Runs of digits are bounded: no real amount has more, and unbounded ones backtrack badly.
_DIGITS = (
    r"(?<!\d)(?:\d{1,3}(?:,\d{2,3}){1,5}(?:\.\d{1,6})?|\d{1,3}(?:[\u00a0\u202f\u2009]\d{3}){1,5}|"
    r"\d{1,12}(?:\.\d{1,6})?)(?!\d)"
)
# Next to a currency, "1 200" and "1.200" are thousands as well.
_CASH = (
    rf"(?:(?<!\d)\d{{1,3}}(?: \d{{3}}){{1,5}}(?!\d)|"
    rf"(?<!\d)\d{{1,3}}(?:\.\d{{3}}){{1,5}}(?:,\d\d)?(?!\d)|{_DIGITS})"
)
_NUM = rf"(?:{_DIGITS})"
_ANY = rf"(?:{_DIGITS}|\b(?:{'|'.join(_WORDS)})\b)"
_MULT = r"(?:\s?(?:k|m|mn|million|thousand|lakhs?|lacs?|crores?|cr)\b)"
_RANGE = r"\s*(?:-|–|—|to|or|and)\s*"
_CODES = "USD|EUR|GBP|INR|CAD|AUD|CHF|SEK|NOK|DKK|JPY|CNY|SGD|NZD|HKD|AED|SAR|ZAR|PLN|CZK|BRL|MXN|THB|PHP|KRW|TRY"
_PREFIX = rf"(?:US\$|CA?\$|AU?\$|NZ\$|S\$|HK\$|R\$|[$€£₹¥₱₩₺]|\b(?:{_CODES})\s?|\bRs\.?\s?)"
_SUFFIX = rf"(?:\s?(?:{_CODES}|euros?|pounds|rupees|dollars|bucks|quid|francs|yen)\b|\s?[€£₹¥₱₩₺]|\s?\$(?!\d))"
_MULTIPLIERS = {
    "k": 1e3,
    "thousand": 1e3,
    "m": 1e6,
    "mn": 1e6,
    "million": 1e6,
    "lakh": 1e5,
    "lac": 1e5,
    "crore": 1e7,
    "cr": 1e7,
}
# "$" stays "$": reading it as USD would be an assumption (it may be CAD, AUD, ...).
_CURRENCIES = {
    "$": "$",
    "dollars": "$",
    "bucks": "$",
    "us$": "USD",
    "c$": "CAD",
    "ca$": "CAD",
    "a$": "AUD",
    "au$": "AUD",
    "nz$": "NZD",
    "s$": "SGD",
    "hk$": "HKD",
    "r$": "BRL",
    "francs": "CHF",
    "¥": "¥",
    "yen": "JPY",
    "€": "EUR",
    "euro": "EUR",
    "euros": "EUR",
    "£": "GBP",
    "pounds": "GBP",
    "quid": "GBP",
    "₹": "INR",
    "rs": "INR",
    "rupees": "INR",
}
_DURATIONS = {  # alias: (unit, factor)
    **dict.fromkeys(("day", "days"), ("day", 1)),
    **dict.fromkeys(("week", "weeks", "wk", "wks"), ("day", 7)),
    **dict.fromkeys(("month", "months", "mth", "mths", "mo", "mos"), ("month", 1)),
    **dict.fromkeys(("year", "years", "yr", "yrs"), ("month", 12)),
    **dict.fromkeys(("hour", "hours", "hr", "hrs"), ("hour", 1)),
    **dict.fromkeys(("minute", "minutes", "min", "mins"), ("minute", 1)),
    **dict.fromkeys(("second", "seconds", "sec", "secs", "s"), ("second", 1)),
}
_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "january jan",
            "february feb",
            "march mar",
            "april apr",
            "may",
            "june jun",
            "july jul",
            "august aug",
            "september sept sep",
            "october oct",
            "november nov",
            "december dec",
        ),
        start=1,
    )
    for name in names.split()
}
_MONTH = rf"(?P<month>{'|'.join(sorted(_MONTHS, key=len, reverse=True))})\b\.?"
_DAY = r"(?P<day>[0-3]?\d)(?:st|nd|rd|th)?\b"
_YEAR = r"(?:,?\s+(?P<year>20\d\d)\b)?"
_DATE_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?P<year>20\d\d)-(?P<nmonth>\d\d)-(?P<day>\d\d)\b",
        r"\b(?P<a>\d{1,2})[/.](?P<b>\d{1,2})[/.](?P<year>20\d\d)\b",
        rf"\b(?P<part>end|middle|mid|start|beginning|early|late)[\s-]+(?:of\s+)?{_MONTH}{_YEAR}",
        rf"\b{_DAY}\s+(?:of\s+)?{_MONTH}{_YEAR}",
        rf"\b{_MONTH}\s+{_DAY}{_YEAR}",
        rf"\b{_MONTH}\s+(?P<year>20\d\d)\b",
        rf"(?<=\bin )(?:the month of )?{_MONTH}|(?<=\bby ){_MONTH.replace('month', 'month2')}",
        r"\b(?P<quarter>q[1-4])\b(?:\s+(?P<year>20\d\d)\b)?",
        r"\b(?:by|on|before|until|next|this|due)\s+"
        r"(?P<weekday>monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    )
]
_PARTS = {"middle": "mid", "beginning": "start"}

_MEASURE = re.compile(
    rf"(?P<low>{_NUM})\s?(?P<unit>dpi|ppi|px|pixels|[kmgt]b|cm|mm|inch(?:es)?|kg|pt)\b",
    re.IGNORECASE,
)
_DIMENSIONS = re.compile(r"\b(?P<low>\d{2,5})\s?[x×]\s?(?P<high>\d{2,5})\b", re.IGNORECASE)
_CLOCK = re.compile(
    r"\b(?P<hour>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)\b(?:\s?(?P<half>[ap])\.?m\b)?|"
    r"\b(?P<hour2>1[0-2]|[1-9])\s?(?P<half2>[ap])\.?m\b",
    re.IGNORECASE,
)
_MONEY = re.compile(
    rf"(?P<sign>-)?(?P<pre>{_PREFIX})(?P<sign2>-)?(?P<low>{_CASH})(?P<m1>{_MULT})?"
    rf"(?:{_RANGE}(?:{_PREFIX})?(?P<high>{_CASH})(?P<m2>{_MULT})?(?!\s*%))?"
    rf"|(?P<slow>{_CASH})(?P<sm1>{_MULT})?(?:{_RANGE}(?P<shigh>{_CASH})(?P<sm2>{_MULT})?)?(?P<suf>{_SUFFIX})",
    re.IGNORECASE,
)
_PERCENT = re.compile(
    rf"(?P<sign>-)?(?P<low>{_NUM})(?:\s?%)?(?:{_RANGE}(?P<high>{_NUM}))?\s?(?:%|per\s?cent\b)",
    re.IGNORECASE,
)
_DURATION = re.compile(
    rf"(?P<low>{_ANY})(?:{_RANGE}(?P<high>{_ANY}))?(?P<plus>\+)?[\s-]?"
    rf"(?P<work>(?:business|working)\s+)?(?P<unit>{'|'.join(sorted(_DURATIONS, key=len, reverse=True))})\b",
    re.IGNORECASE,
)
_COUNT = re.compile(
    rf"(?<![\w.#])(?P<low>{_ANY})(?P<mult>k\b)?(?:{_RANGE}(?P<high>{_ANY}))?(?P<plus>\+)?"
    r"(?P<sep>\s+|-)(?=(?P<rest>[^\W\d_]+(?:[ \t-]+[^\W\d_]+){0,3}))",
    re.IGNORECASE,
)
_BARE = re.compile(rf"(?<![\w.,/#-])(?P<low>{_NUM})(?![\w/%]|[.,]\d)")

_APPROX_BEFORE = re.compile(
    r"(?:~|≈|\b(?:around|about|approximately|approx\.?|roughly|circa|ca\.|nearly|almost|"
    r"estimated(?: at)?|ballpark(?: of)?|somewhere (?:around|near|between)|probably|maybe|say))\s*$",
    re.IGNORECASE,
)
_APPROX_AFTER = re.compile(
    r"^\s*(?:or so|ish\b|-ish\b|give or take|approx|roughly|more or less)", re.I
)
_MAX_BEFORE = re.compile(
    r"\b(?:up to|no more than|not more than|at most|max(?:imum|\.)?(?:\s+\w+){0,2}?(?:\s+(?:of|is))?|"
    r"under|below|less than|fewer than|(?:not|never|cannot|can't)(?: to)? exceed|not exceeding|"
    r"capped at|cap(?: of| is)?|limit(?:ed to| of| is)|ceiling(?: of| is)?)\s*:?\s*$",
    re.IGNORECASE,
)
_MIN_BEFORE = re.compile(
    r"\b(?:at least|no less than|not less than|no fewer than|min(?:imum|\.)?(?:\s+\w+){0,2}?"
    r"(?:\s+(?:of|is))?|over|more than|above|starting (?:at|from))\s*:?\s*$",
    re.IGNORECASE,
)
# "don't show us more than 2 concepts" is a maximum, not a minimum.
_NOT_MORE = re.compile(
    r"(?:n['’]t|\bnot|\bcannot|\bnever|\bcant|\bdont)\b[^.;,\n]{0,30}\b(?:more than|over|above|beyond)\s*$",
    re.IGNORECASE,
)
_MAX_AFTER = re.compile(
    r"^(?:[^.;\n]{0,28}?(?:cannot|can['’]?t|not|no|never)(?: to| be)? (?:go (?:over|above|beyond)|exceed(?:ed)?\b|"
    r"a (?:cent|penny)))|^\s*(?:max(?:imum)?\b|tops\b|at (?:the )?most\b|or (?:less|fewer|under)\b)|"
    r"^\s*[.,;]?\s*(?:and |but )?(?:not|no) (?:a (?:cent|penny) )?more\b(?! than)",
    re.I,
)
_MIN_AFTER = re.compile(r"^\s*(?:min(?:imum)?\b|at least\b|or (?:more|above)\b|\+)", re.I)

_CADENCE_AFTER = re.compile(
    r"^[^.;,\n]{0,12}?(?:/|\bper\s+|\ban?\s+|\beach\s+|\bevery\s+)"
    r"(?P<unit>hour|hr|day|week|wk|month|mo|quarter|year|yr|page|user|item)\b",
    re.IGNORECASE,
)
_CADENCE_WORD = re.compile(
    r"\b(?P<word>hourly|daily|weekly|monthly|quarterly|yearly|annual(?:ly)?|"
    r"one[- ]?time|one[- ]?off|lump sum)\b",
    re.IGNORECASE,
)
_CADENCE_NAMES = {
    "hr": "hour",
    "wk": "week",
    "mo": "month",
    "yr": "year",
    "hourly": "hour",
    "daily": "day",
    "weekly": "week",
    "monthly": "month",
    "quarterly": "quarter",
    "yearly": "year",
    "annual": "year",
    "annually": "year",
}
_NOT_UNITS = frozenset(
    word_list(
        """
    a an the and or of to for in on at by with from is are be was were will would should can may
    might must that which who this these those it its we our i my you your they per if but as so
    than then when where while including include plus each total max maximum min minimum tops
    only altogether overall ideally please not no max time off more thing things day place other
    others another
    """
    )
)
_IRREGULAR_PLURALS = {"people": "person", "staff": "staff", "children": "child", "men": "man"}
# "2 rounds of revisions" is a count of revisions as much as of rounds.
_ROUNDS = re.compile(r"\s+of\s+(?P<unit>revisions?|changes|edits|amends)\b", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Quantity:
    kind: Kind
    unit: str
    low: float
    high: float
    start: int
    end: int
    masks: tuple[tuple[int, int], ...] = ()
    qualifier: str = ""
    bound: Bound | None = None
    approx: bool = False
    cadence: str | None = None
    date: tuple | None = None

    def same_amount(self, other: "Quantity") -> bool:
        if self.date or other.date:
            return self.date is not None and other.date is not None and self._same_date(other)
        if self.kind == "number":  # a bare claim may match a unit, never invent one
            return (self.low, self.high) == (other.low, other.high)
        return (self.kind, self.unit, self.low, self.high) == (
            other.kind,
            other.unit,
            other.low,
            other.high,
        )

    def _same_date(self, evidence: "Quantity") -> bool:
        """``self`` may be less specific than the evidence about the year, never more."""
        if "ambiguous" in (self.date[0], evidence.date[0]):
            return self.date == evidence.date
        return self.date[1:] == evidence.date[1:] and self.date[0] in (None, evidence.date[0])


def singular(word: str) -> str:
    word = word.lower()
    if word in _IRREGULAR_PLURALS:
        return _IRREGULAR_PLURALS[word]
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith(("sses", "shes", "ches", "xes")):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


@lru_cache(maxsize=512)
def parse_quantities(text: str) -> list[Quantity]:
    found: list[Quantity] = []
    masked = text

    def consume(pattern: re.Pattern, build) -> None:
        """Collect one kind of quantity, then hide it from the patterns that follow."""
        nonlocal masked
        pieces, position = [], 0
        for match in pattern.finditer(masked):
            quantity = build(match)
            if quantity is not None:
                found.append(quantity)
                start = max(quantity.start, position)
                end = max(quantity.end, start)
                pieces += [masked[position:start], "\x00" * (end - start)]
                position = end
        masked = "".join(pieces) + masked[position:]

    for pattern in _DATE_PATTERNS:
        consume(pattern, _date)
    consume(_CLOCK, _clock)
    consume(_MONEY, _money)
    consume(_PERCENT, lambda m: _simple(m, "percent", "%"))
    consume(_DIMENSIONS, lambda m: _simple(m, "measure", "dimensions"))
    consume(_MEASURE, lambda m: _simple(m, "measure", singular(m["unit"])))
    consume(_DURATION, _duration)
    consume(_COUNT, _count)
    consume(_BARE, lambda m: _simple(m, "number", ""))
    return sorted((_qualify(text, q) for q in found), key=lambda q: q.start)


def quantities_between(text: str, start: int, end: int) -> list[Quantity]:
    """The quantities lying completely inside ``text[start:end]``."""
    found = parse_quantities(text)
    first = bisect_left(found, start, key=lambda q: q.start)
    last = bisect_left(found, end, lo=first, key=lambda q: q.start)
    return [q for q in found[first:last] if q.end <= end]


def _before(match: re.Match, reach: int = 40) -> str:
    return match.string[max(0, match.start() - reach) : match.start()]


def _value(raw: str, mult: str | None = None) -> float:
    raw = re.sub(r"[,\s]", "", raw.lower())
    value = float(_WORDS[raw]) if raw in _WORDS else float(raw)
    if mult:
        value *= _MULTIPLIERS[mult.strip().lower().removesuffix("s")]
    return value


def _simple(match: re.Match, kind: Kind, unit: str) -> Quantity:
    groups = match.groupdict()
    low = _value(groups["low"])
    high = _value(groups["high"]) if groups.get("high") else low
    if groups.get("sign"):
        low, high = -high, -low
    return Quantity(kind, unit, low, high, *match.span(), masks=(match.span(),))


def _clock(match: re.Match) -> Quantity:
    hour = int(match["hour"] or match["hour2"])
    half = (match["half"] or match["half2"] or "").lower()
    if half:
        hour = hour % 12 + (12 if half == "p" else 0)
    minutes = hour * 60 + int(match["minute"] or 0)
    return Quantity("measure", "clock", minutes, minutes, *match.span(), masks=(match.span(),))


def _cash(raw: str, mult: str | None) -> float:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d\d)?", raw):  # 1.500,00
        raw = raw.replace(".", "").replace(",", ".")
    return _value(raw, mult)


def _money(match: re.Match) -> Quantity | None:
    g = match.groupdict()
    raw_unit = (g["pre"] or g["suf"]).strip().lower().rstrip(".")
    unit = _CURRENCIES.get(raw_unit, raw_unit.upper())
    low_raw, high_raw = g["low"] or g["slow"], g["high"] or g["shigh"]
    low_mult, high_mult = g["m1"] or g["sm1"], g["m2"] or g["sm2"]
    end = match.end()
    joined_by_and = high_raw and re.search(r"\band\b", match.group(), re.IGNORECASE)
    if joined_by_and and not re.search(r"\bbetween\s+$", _before(match), re.I):
        # "between $2k and $3k" is a range; "$500 and $700" are two amounts.
        high_raw, end = None, match.end("m1" if g["m1"] else "low")
        if g["slow"]:
            return None
    if high_raw:
        high = _cash(high_raw, high_mult)
        low = _cash(low_raw, low_mult or high_mult)
        if high <= low:  # "$500 and 3 pages" is not a range
            high, end = _cash(low_raw, low_mult), match.end("m1" if g["m1"] else "low")
            low = high
            if g["slow"]:
                return None
    else:
        low = high = _cash(low_raw, low_mult)
    if g["sign"] or g["sign2"]:
        low, high = -high, -low
    span = (match.start(), end)
    return Quantity("money", unit, low, high, *span, masks=(span,))


def _duration(match: re.Match) -> Quantity | None:
    unit, factor = _DURATIONS[match["unit"].lower()]
    if match["unit"].lower() == "s" and (
        not match["low"][-1].isdigit() or _value(match["low"]) > 99
    ):
        return None  # "1990s"
    if match["work"]:
        unit = "workday"
    low = _value(match["low"])
    high = _value(match["high"]) if match["high"] else low
    return Quantity(
        "duration", unit, low * factor, high * factor, *match.span(), masks=(match.span(),)
    )


# "phase one", "version 2", "PDF/X-4": a name, not an amount.
_NOT_COUNTED = frozenset(word_list("factor way step fold sided ply"))
_ORDINAL_NAME = re.compile(
    r"(?:\b(?:phase|step|version|tier|level|part|stage|option|sprint|section|chapter|type|no\.?|"
    r"number|room|unit|studio)\s+|[A-Za-z]-)$",
    re.IGNORECASE,
)
_ABOUT_REVISIONS = re.compile(
    r"\b(?:revisions?|amends|amendments?|edits?|changes?|corrections?)\b", re.I
)


def _count(match: re.Match) -> Quantity | None:
    if _ORDINAL_NAME.search(_before(match)):
        return None
    words = [(w.group().lower(), w.span()) for w in re.finditer(r"[^\W\d_]+", match["rest"])]
    run = []
    for word, span in words:
        if word in _NOT_UNITS:
            break
        run.append((word, span))
        if match["sep"] == "-" or singular(word) != word or word in _IRREGULAR_PLURALS:
            break
    if not run or run[0][0] in _NOT_COUNTED:
        return None
    low = _value(match["low"], match["mult"])
    head, head_span = run[-1] if singular(run[-1][0]) != run[-1][0] or low == 1 else run[0]
    if head in _IRREGULAR_PLURALS:
        head, head_span = run[-1]
    base = match.start("rest")
    start, end = match.start(), base + head_span[1]
    unit = singular(head)
    rounds = _ROUNDS.match(match.string, end) if unit in ("round", "set") else None
    if rounds:
        unit, end = "revision", rounds.end()
    elif unit == "round" and _ABOUT_REVISIONS.search(match.string[max(0, start - 45) : end + 25]):
        unit = "revision"
    masks = ((start, base), (base + head_span[0], end))
    qualifier = " ".join(word for word, _ in run if word != head)
    high = _value(match["high"]) if match["high"] else low
    return Quantity("count", unit, low, high, start, end, masks=masks, qualifier=qualifier)


def _date(match: re.Match) -> Quantity | None:
    g = match.groupdict()
    year = int(g["year"]) if g.get("year") else None
    span = match.span()
    if g.get("a"):
        a, b = int(g["a"]), int(g["b"])
        if a <= 12 and b <= 12 and a != b:
            value = ("ambiguous", match.group())
        else:
            day, month = (a, b) if b <= 12 else (b, a)
            value = (year, month, day)
    elif g.get("quarter"):
        value = (year, g["quarter"].upper(), None)
    elif g.get("weekday"):
        value = (None, "weekday", g["weekday"].lower())
        span = match.span("weekday")
    elif g.get("nmonth"):
        value = (year, int(g["nmonth"]), int(g["day"]))
    else:
        month = _MONTHS[(g.get("month") or g["month2"]).lower()]
        part = g.get("part")
        day = int(g["day"]) if g.get("day") else None
        value = (year, month, _PARTS.get(part.lower(), part.lower()) if part else day)
    return Quantity("date", "date", 0, 0, *span, masks=(span,), date=value)


def _qualify(text: str, q: Quantity) -> Quantity:
    before = re.split(r"[\n;]", text[max(0, q.start - 45) : q.start])[-1]
    after = text[q.end : q.end + 60].split("\n")[0]
    approx = bool(_APPROX_BEFORE.search(before) or _APPROX_AFTER.match(after))
    bound: Bound | None = None
    if q.kind != "date":
        stripped = _APPROX_BEFORE.sub("", before)
        if _NOT_MORE.search(before) or _MAX_BEFORE.search(stripped) or _MAX_AFTER.match(after):
            bound = "max"
        elif (
            _MIN_BEFORE.search(stripped) or _MIN_AFTER.match(after) or "+" in text[q.start : q.end]
        ):
            bound = "min"
    cadence = None
    if q.kind in ("money", "count"):
        follow = _CADENCE_AFTER.match(after)
        near = re.split(r"[.;,]\s", before)[-1] + " \x00 " + re.split(r"[.;,]", after)[0]
        word = _CADENCE_WORD.search(near)
        if follow:
            name = follow["unit"].lower()
            cadence = _CADENCE_NAMES.get(name, name)
        elif word:
            name = word["word"].lower()
            cadence = _CADENCE_NAMES.get(name, "once")
    return replace(q, approx=approx, bound=bound, cadence=cadence)
