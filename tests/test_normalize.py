import json
from pathlib import Path

from sfbench.items import Item
from sfbench.normalize.parser import normalize_transcript, score_transcript


def make_item(category: str, target: str, value: str, accepted: list[str] | None = None,
              written: str | None = None) -> Item:
    return Item(
        id="synthetic-test-item",
        category=category,
        written=written or f"Please read {target} aloud.",
        target_span=target,
        value=value,
        accepted_spoken=accepted or [target],
    )


def test_number_parser_handles_mixed_words_digits_and_trailing_zero() -> None:
    item = make_item("numbers", "73,084.60", "73084.60")
    assert normalize_transcript("seventy-three thousand 84 point six zero", item) == "73084.60"
    assert normalize_transcript("forty second", make_item("numbers", "42nd", "42")) == "42"


def test_currency_parser_resolves_major_units_and_indian_scales() -> None:
    usd = make_item("currency", "$9,876.40", "9876.40 USD")
    assert normalize_transcript("nine thousand eight hundred seventy-six dollars and forty cents", usd) == "9876.40 USD"
    eur = make_item("currency", "€600,25", "600.25 EUR")
    assert normalize_transcript("six hundred euros and twenty-five cents", eur) == "600.25 EUR"
    inr = make_item("currency", "₹234,567.08", "234567.08 INR")
    assert normalize_transcript("two lakh thirty-four thousand five hundred sixty-seven rupees and eight paise", inr) == "234567.08 INR"


def test_date_parser_handles_compound_ordinals_years_and_locale() -> None:
    spoken = make_item("dates_times", "May 21, 2032", "2032-05-21")
    assert normalize_transcript("May twenty-first, twenty thirty-two", spoken) == "2032-05-21"
    us = make_item("dates_times", "04/09/2031", "2031-04-09", written="US report date: 04/09/2031")
    uk = make_item("dates_times", "04/09/2031", "2031-09-04", written="UK report date: 04/09/2031")
    assert normalize_transcript("04/09/2031", us) == "2031-04-09"
    assert normalize_transcript("04/09/2031", uk) == "2031-09-04"


def test_time_parser_handles_split_meridiem_and_spoken_24_hour_forms() -> None:
    morning = make_item("dates_times", "8:20 AM", "08:20")
    assert normalize_transcript("eight twenty A M", morning) == "08:20"
    evening = make_item("dates_times", "9:15 PM", "21:15")
    assert normalize_transcript("quarter past nine P M", evening) == "21:15"
    military = make_item("dates_times", "21:10", "21:10")
    assert normalize_transcript("twenty-one ten", military) == "21:10"
    assert normalize_transcript("oh nine forty-five", military) == "09:45"
    assert normalize_transcript("six hundred", military) == "06:00"


def test_phone_extensions_and_id_digit_groups() -> None:
    phone = make_item("phone_id_acronym", "+1 (415) 555-1234 ext. 200", "+14155551234 ext 200")
    transcript = "plus one, four one five, five five five, one two three four, extension two zero zero"
    assert normalize_transcript(transcript, phone) == "+14155551234 ext 200"
    identifier = make_item("phone_id_acronym", "QZ-1407-W3", "QZ1407W3")
    assert normalize_transcript("Q Z, one four oh seven, W, three", identifier) == "QZ1407W3"
    assert normalize_transcript("Q Z, fourteen oh seven, W, three", identifier) == "QZ1407W3"


def test_spoken_acronym_alias_uses_item_data_without_hardcoded_entries() -> None:
    acronym = make_item("phone_id_acronym", "RUNE", "RUNE", ["roo-nay"])
    assert normalize_transcript("roo-nay", acronym) == "RUNE"


def test_entity_matching_ignores_case_and_punctuation() -> None:
    item = make_item("names", "Tavren Q'Zari", "Tavren Q'Zari", ["Tavren Q'Zari"])
    assert score_transcript("TAVREN Q ZARI", item)


def test_normalizer_source_has_no_reviewed_item_ids() -> None:
    root = Path(__file__).resolve().parents[1]
    reviewed_file = root / "data" / "items" / "candidates_reviewed.jsonl"
    source = "\n".join(path.read_text(encoding="utf-8") for path in (root / "src" / "sfbench" / "normalize").rglob("*.py"))
    ids = [json.loads(line)["id"] for line in reviewed_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    for item_id in ids:
        assert item_id not in source, f"reviewed item id leaked into normalizer: {item_id}"
