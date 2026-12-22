"""Quote location and offset conversion.

Offsets are Python code points internally and UTF-16 code units on the wire, so that
``source.slice(start, end)`` works directly in JavaScript.
"""

from dataclasses import dataclass
from functools import lru_cache

_FOLD = {
    **dict.fromkeys("‘’‚‛′`", "'"),
    **dict.fromkeys("“”„‟″", '"'),
    **dict.fromkeys("‐‑‒–—―−", "-"),
}
_INVISIBLE = frozenset("\u200b\u200c\u200d\u2060\ufeff\u00ad")


@dataclass(frozen=True, slots=True)
class QuoteMatch:
    start: int
    end: int
    exact: bool


def word_list(text: str) -> list[str]:
    return text.split()


def utf16_index(text: str, index: int) -> int:
    """Convert a code-point index into a UTF-16 code-unit index."""
    return index + sum(1 for char in text[:index] if ord(char) > 0xFFFF)


@lru_cache(maxsize=64)
def _fold(text: str) -> tuple[str, tuple[int, ...]]:
    """Fold quotes, dashes and whitespace; return the text and each char's original index."""
    chars: list[str] = []
    origin: list[int] = []
    for index, char in enumerate(text):
        if char in _INVISIBLE:
            continue
        folded = " " if char.isspace() else _FOLD.get(char, char)
        if folded == " " and chars and chars[-1] == " ":
            continue
        chars.append(folded)
        origin.append(index)
    return "".join(chars), tuple(origin)


def locate_quote(text: str, quote: str) -> list[QuoteMatch]:
    """Find every occurrence of ``quote``.

    Exact matches win. Otherwise only typography may differ (curly quotes, dash style,
    whitespace runs, invisible characters); wording and letter case may not. The span
    always refers to the original text.
    """
    if not quote.strip():
        return []
    exact = list(_occurrences(text, quote))
    if exact:
        return [QuoteMatch(start, start + len(quote), True) for start in exact]

    folded, origin = _fold(text)
    needle = _fold(quote)[0].strip()
    if not needle:
        return []
    return [
        QuoteMatch(origin[start], origin[start + len(needle) - 1] + 1, False)
        for start in _occurrences(folded, needle)
    ]


def _occurrences(text: str, needle: str):
    start = text.find(needle)
    while start != -1:
        yield start
        start = text.find(needle, start + len(needle))


def cuts_a_token(text: str, start: int, end: int) -> bool:
    """True if the span begins or ends inside a word or number ("$50" out of "$500")."""
    return _joined(text, start) or _joined(text, end)


def _joined(text: str, index: int) -> bool:
    if index <= 0 or index >= len(text):
        return False
    before, after = text[index - 1], text[index]
    if before.isalnum() and after.isalnum():
        return True
    # "1|,000", "1,|000", "2|.5"
    if after in ",." and before.isdigit():
        return index + 1 < len(text) and text[index + 1].isdigit()
    # "1 200" with an ordinary, non-breaking or thin space
    group = text[index : index + 3]
    if before in " \u00a0\u202f\u2009" and len(group) == 3 and group.isdigit():
        return (
            index >= 2 and text[index - 2].isdigit() and not text[index + 3 : index + 4].isdigit()
        )
    return before in ",." and after.isdigit() and index >= 2 and text[index - 2].isdigit()
