import json
from dataclasses import replace
from pathlib import Path

import pytest

from sfbench.items import Item
from sfbench.normalize.cases import read_cases
from sfbench.normalize.cases import validate_cases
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


def test_date_parser_handles_compound_ordinals_and_numeric_dates() -> None:
    spoken = make_item("dates_times", "May 21, 2032", "2032-05-21")
    assert normalize_transcript("May twenty-first, twenty thirty-two", spoken) == "2032-05-21"
    ambiguous = make_item("dates_times", "04/09/2031", "2031-04-09")
    assert normalize_transcript("04/09/2031", ambiguous) is None
    assert normalize_transcript("13/09/2031", ambiguous) == "2031-09-13"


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


def test_spoken_acronym_uses_written_form_not_pronunciation_alias() -> None:
    acronym = make_item("phone_id_acronym", "RUNE", "RUNE", ["roo-nay"])
    assert normalize_transcript("roo-nay", acronym) is None
    assert normalize_transcript("R U N E", acronym) == "RUNE"


def test_entity_matching_ignores_case_and_punctuation() -> None:
    item = make_item("names", "Tavren Q'Zari", "Tavren Q'Zari", ["Tavren Q'Zari"])
    assert score_transcript("TAVREN Q ZARI", item)
    assert not score_transcript("Tavren Kay Zari", item)


def test_entity_matches_carrier_windows_with_token_boundaries() -> None:
    name = make_item("names", "Aoife Featherstonehaugh", "Aoife Featherstonehaugh")
    term = make_item("domain_terms", "quetiapine", "quetiapine")
    assert score_transcript("The person's name is Aoife Featherstonehaugh.", name)
    assert score_transcript("The glossary entry is quetiapine.", term)
    assert score_transcript("The glossary entry is queti-apine.", term)
    assert not score_transcript("The glossary entry is prequetiapineX.", term)


def test_entity_matches_spelled_letters_with_periods_and_spaces() -> None:
    item = make_item("names", "NVIDIA", "NVIDIA")
    assert score_transcript("The company name is N.V.I.D.I.A..", item)
    assert score_transcript("The company name is N V I D I A.", item)


def test_entity_hyphen_and_space_splits_pass_in_carrier() -> None:
    item = make_item("names", "Tavren Q'Zari", "Tavren Q'Zari")
    assert score_transcript("The person's name is Tavren Q-Zari.", item)
    assert score_transcript("The person's name is Tavren Q Zari.", item)


def test_entity_key_maps_non_decomposing_letters() -> None:
    item = make_item("domain_terms", "Ølß æther", "Ølß æther")
    assert score_transcript("olss-aether", item)


def test_numeric_currency_phone_and_time_equivalence() -> None:
    number = make_item("numbers", "15,636", "15636")
    assert score_transcript("15,636.00", number)
    assert not score_transcript("15,637.00", number)
    usd = make_item("currency", "$4", "4.00 USD")
    cad = make_item("currency", "C$4", "4.00 CAD")
    assert score_transcript("four dollars", usd)
    assert not score_transcript("four dollars", cad)
    phone = make_item("phone_id_acronym", "+1 415 555 0199", "+14155550199")
    assert score_transcript("415 555 0199", phone)
    phone_ext = make_item("phone_id_acronym", "+1 415 555 0199 ext 42", "+14155550199 ext 42")
    assert not score_transcript("415 555 0199", phone_ext)
    item_12h = make_item("dates_times", "7:30 PM", "19:30")
    assert score_transcript("7:30 PM", item_12h)
    assert not score_transcript("7:30", item_12h)


def test_currency_parser_handles_digit_word_hybrids_and_minor_units() -> None:
    chf = make_item("currency", "CHF 744,321.05", "744321.05 CHF")
    assert normalize_transcript("seven hundred forty-four thousand three hundred twenty-1 Swiss francs five rappen", chf) == "744321.05 CHF"
    eur = make_item("currency", "€108.662,25", "108662.25 EUR")
    assert score_transcript("108,662 euros and 25 cents", eur)
    cad = make_item("currency", "C$656,282.75", "656282.75 CAD")
    assert score_transcript("656,282.75 Canadian dollars", cad)
    jpy = make_item("currency", "¥659,668", "659668 JPY")
    assert score_transcript("6 hundred fifty-nine thousand six hundred sixty-eight yen", jpy)


def test_currency_matches_value_inside_carrier_transcript() -> None:
    item = make_item("currency", "€108.662,25", "108662.25 EUR")
    assert score_transcript("The invoice amount is €108.662,25.", item)
    assert score_transcript("The invoice amount is 108,662 euros and 25 cents.", item)


def test_currency_prefixes_accept_attached_and_spaced_amounts() -> None:
    aud = make_item("currency", "A$132,256.10", "132256.10 AUD")
    cad = make_item("currency", "C$96,721.25", "96721.25 CAD")
    assert score_transcript("The invoice amount is A$132,256.10.", aud)
    assert score_transcript("The invoice amount is A$ 132,256.10.", aud)
    assert score_transcript("The invoice amount is C$96,721.25.", cad)
    assert score_transcript("The invoice amount is C$ 96,721.25.", cad)


def test_currency_extraction_ignores_fillers_and_surrounding_commas() -> None:
    item = make_item("currency", "A$317,593.25", "317593.25 AUD")
    transcript = "The invoice amount is, um, A$ 317,593.25, as agreed."
    assert score_transcript(transcript, item)


def test_validator_checks_carrier_currency_proposed_value_from_extracted_span(tmp_path: Path) -> None:
    item = replace(make_item("currency", "A$317,593.25", "317593.25 AUD"), reviewed=True)
    path = tmp_path / "carrier-currency.jsonl"
    row = {
        "case_id": "carrier-currency", "item_id": item.id,
        "transcript": "The invoice amount is, um, A$ 317,593.25, as agreed.",
        "proposed_value": item.value, "expected_pass": True, "checked": True,
        "exclude": False, "author": "test", "verifier": "test",
    }
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert validate_cases(path, [item], categories={"currency"}, minimum_per_category=1)


def test_number_parser_handles_decimal_scale_words() -> None:
    item = make_item("numbers", "83,809,000,000", "83809000000")
    assert score_transcript("83.809 billion", item)


def test_date_parser_handles_ordinal_day_before_month_and_digit_year() -> None:
    item = make_item("dates_times", "01/10/2029", "2029-10-01")
    assert score_transcript("1st of October 2029", item)
    assert score_transcript("the sixth of December, 2 thousand twenty-four",
                            make_item("dates_times", "06/12/2024", "2024-12-06"))
    assert score_transcript("October 1st twenty twenty-nine",
                            make_item("dates_times", "01/10/2029", "2029-10-01"))


def test_clock_parser_handles_punctuation_and_compact_24_hour_form() -> None:
    item = make_item("dates_times", "9:15 PM", "21:15")
    assert score_transcript("9:15 p.m.", item)
    assert score_transcript("0600", make_item("dates_times", "06:00", "06:00"))


def test_spoken_id_requires_every_letter_and_digit() -> None:
    item = make_item("phone_id_acronym", "TR-1438-M3", "TR1438M3")
    assert score_transcript("t r one thousand four hundred thirty-eight m three", item)
    assert not score_transcript("t r one thousand four hundred thirty-eight m two", item)
    assert not score_transcript("t r one thousand four hundred thirty-eight", item)
    assert not score_transcript("t r one thousand four hundred thirty-eight m", item)


def test_acronym_and_equals_ampersand_without_changing_embedded_and() -> None:
    acronym = make_item("phone_id_acronym", "R&D", "R&D")
    brand = make_item("phone_id_acronym", "BRAND", "BRAND")
    assert score_transcript("R and D", acronym)
    assert score_transcript("BRAND", brand)


def test_phone_extension_must_match_but_plus_one_may_be_omitted() -> None:
    item = make_item("phone_id_acronym", "+1 (415) 555-0199 ext. 42", "+14155550199 ext 42")
    assert score_transcript("415 555 0199 extension 42", item)
    assert not score_transcript("415 555 0199", item)
    assert not score_transcript("415 555 0199 extension 43", item)
    assert not score_transcript("415 555 0189 extension 42", item)


def test_ordinal_target_requires_ordinal_transcript() -> None:
    item = make_item("numbers", "236th", "236")
    assert not score_transcript("236", item)
    assert score_transcript("236th", item)
    assert score_transcript("two hundred thirty-sixth", item)


def test_verified_case_schema_and_optional_fields(tmp_path: Path) -> None:
    path = tmp_path / "synthetic-cases.jsonl"
    row = {
        "case_id": "synthetic-case", "item_id": "synthetic-test-item", "transcript": "sample",
        "proposed_value": "NO_MATCH", "expected_pass": False, "checked": True, "exclude": False,
        "author": "Codex", "verifier": "Claude", "exclude_reason": "", "note": "synthetic",
    }
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert read_cases(path) == [row]


def test_unverified_draft_case_may_omit_verifier(tmp_path: Path) -> None:
    path = tmp_path / "draft-cases.jsonl"
    row = {
        "case_id": "draft-case", "item_id": "synthetic-test-item", "transcript": "sample",
        "proposed_value": "NO_MATCH", "expected_pass": False, "checked": False, "exclude": False,
        "author": "codex",
    }
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert read_cases(path) == [row]


def test_validator_rejects_nonexcluded_case_outside_frozen_reviewed_set(tmp_path: Path) -> None:
    path = tmp_path / "unreviewed-case.jsonl"
    row = {
        "case_id": "unreviewed-case", "item_id": "not-frozen", "transcript": "sample",
        "proposed_value": "NO_MATCH", "expected_pass": False, "checked": False,
        "exclude": False, "author": "test",
    }
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    reviewed = make_item("names", "reviewed name", "reviewed name")
    with pytest.raises(ValueError, match="unknown or unreviewed item id 'not-frozen'"):
        validate_cases(path, [reviewed])


def test_normalizer_source_has_no_reviewed_item_ids() -> None:
    root = Path(__file__).resolve().parents[1]
    reviewed_file = root / "data" / "items" / "candidates_reviewed.jsonl"
    source = "\n".join(path.read_text(encoding="utf-8") for path in (root / "src" / "sfbench" / "normalize").rglob("*.py"))
    ids = [json.loads(line)["id"] for line in reviewed_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    for item_id in ids:
        assert item_id not in source, f"reviewed item id leaked into normalizer: {item_id}"
