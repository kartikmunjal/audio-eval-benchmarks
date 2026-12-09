from sfbench.items import Item
from sfbench.normalize.parser import normalize_transcript, score_transcript


def make_item(category: str, target: str, value: str, accepted: list[str] | None = None,
              written: str | None = None) -> Item:
    return Item(
        id="test-0001",
        category=category,
        written=written or f"Please read {target} aloud.",
        target_span=target,
        value=value,
        accepted_spoken=accepted or [target],
    )


def test_number_parser_handles_mixed_words_digits_and_trailing_zero() -> None:
    item = make_item("numbers", "1,204.50", "1204.50")
    assert normalize_transcript("one thousand 2 hundred four point five zero", item) == "1204.50"
    assert normalize_transcript("twenty first", make_item("numbers", "21st", "21")) == "21"


def test_currency_parser_handles_word_amount_and_non_us_currency() -> None:
    usd = make_item("currency", "$1,204.50", "1204.50 USD")
    assert normalize_transcript("one thousand two hundred four dollars and fifty cents", usd) == "1204.50 USD"
    cad = make_item("currency", "C$3.05", "3.05 CAD")
    assert normalize_transcript("three Canadian dollars and five cents", cad) == "3.05 CAD"


def test_date_parser_handles_spoken_month_and_ambiguous_numeric_locale() -> None:
    spoken = make_item("dates_times", "March 7, 2026", "2026-03-07")
    assert normalize_transcript("march seventh twenty twenty six", spoken) == "2026-03-07"
    assert normalize_transcript("march twenty first twenty twenty six", spoken) == "2026-03-21"
    us = make_item("dates_times", "03/07/2026", "2026-03-07", written="The US report date is 03/07/2026.")
    uk = make_item("dates_times", "03/07/2026", "2026-07-03", written="The UK report date is 03/07/2026.")
    assert normalize_transcript("03/07/2026", us) == "2026-03-07"
    assert normalize_transcript("03/07/2026", uk) == "2026-07-03"


def test_time_parser_handles_oh_zero_and_24_hour_time() -> None:
    item = make_item("dates_times", "1:05 PM", "13:05")
    assert normalize_transcript("one oh five pm", item) == "13:05"
    military = make_item("dates_times", "13:05", "13:05")
    assert normalize_transcript("thirteen oh five", military) == "13:05"


def test_phone_id_and_spoken_acronym_parsing() -> None:
    phone = make_item("phone_id_acronym", "+1 (206) 555-1000 ext. 200", "+12065551000 ext 200")
    transcript = "plus one, two zero six, five five five, one zero zero zero, extension two hundred"
    assert normalize_transcript(transcript, phone) == "+12065551000 ext 200"
    identifier = make_item("phone_id_acronym", "AB-1400-A1", "AB1400A1")
    assert normalize_transcript("A B, one thousand four hundred, A, one", identifier) == "AB1400A1"
    acronym = make_item("phone_id_acronym", "NASA", "NASA", ["nassa"])
    assert normalize_transcript("nassa", acronym) == "NASA"


def test_entity_matching_ignores_case_and_punctuation() -> None:
    item = make_item("names", "Aisling O'Shaughnessy", "Aisling O'Shaughnessy",
                     ["Aisling O'Shaughnessy"])
    assert score_transcript("AISLING O SHAUGHNESSY", item)
