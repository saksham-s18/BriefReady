import pytest

from app.services.validation.text import locate_quote, utf16_index


def test_exact_quote_is_located_at_its_offsets() -> None:
    match = locate_quote("We need a blog.", "a blog")[0]
    assert (match.start, match.end, match.exact) == (8, 14, True)


@pytest.mark.parametrize(
    ("text", "quote", "original"),
    [
        ("We don’t need “extras”.", 'don\'t need "extras"', "don’t need “extras”"),
        ("We need\r\n  a blog", "need a blog", "need\r\n  a blog"),
        ("Budget: 2,000–3,000", "2,000-3,000", "2,000–3,000"),
        ("We need a pay\u200bment page", "payment page", "pay\u200bment page"),
    ],
)
def test_typographic_differences_map_back_to_the_original(text, quote, original) -> None:
    match = locate_quote(text, quote)[0]
    assert text[match.start : match.end] == original
    assert match.exact is False


@pytest.mark.parametrize("quote", ["a shop", "", "   ", "A BLOG"])
def test_text_not_in_the_source_is_not_located(quote) -> None:
    assert locate_quote("We need a blog.", quote) == []


def test_every_occurrence_is_returned() -> None:
    assert [m.start for m in locate_quote("blog and blog", "blog")] == [0, 9]


def test_utf16_index_counts_astral_characters_as_two_units() -> None:
    text = "🎉 café blog"
    start = text.index("blog")
    units = text.encode("utf-16-le")
    begin = utf16_index(text, start)
    assert begin == start + 1
    assert units[begin * 2 : (begin + 4) * 2].decode("utf-16-le") == "blog"
