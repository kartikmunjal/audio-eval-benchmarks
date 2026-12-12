import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.build_natural import (
    DOMAIN_MAX_ZIPF,
    _dedupe_entity_candidates,
    _domain_term_eligible,
    _full_person_name,
)
from sfbench.items.natural_labels import numeric_targets, parse_natural_target


def test_currency_scales_are_in_span_and_canonical_value():
    targets = numeric_targets("It was worth $3 million, then €2.5bn.")
    assert targets["currency"] == ["$3 million", "€2.5bn"]
    assert parse_natural_target("currency", targets["currency"][0])[0] == "3000000 USD"
    assert parse_natural_target("currency", targets["currency"][1])[0] == "2500000000 EUR"
    assert numeric_targets("The price was £56 13s.")["currency"] == []


def test_year_date_fragments_and_product_digits_are_excluded():
    targets = numeric_targets("In 2024, on May 3, the iPhone 15 sold 12 units.")
    assert targets["numbers"] == ["12"]
    assert targets["dates_times"] == []
    date_targets = numeric_targets("The event occurred on May 3, 2020.")
    assert date_targets["dates_times"] == ["May 3, 2020"]
    assert date_targets["numbers"] == []
    assert parse_natural_target("dates_times", "September 31, 1914") is None


def test_names_require_complete_person_name_and_person_cue():
    assert _full_person_name("Ada Lovelace", "Ada Lovelace was an English mathematician.") == "Ada Lovelace"
    assert _full_person_name("Acme Corporation", "Acme Corporation was a technology company.") is None
    assert _full_person_name(
        "Acme Corporation",
        "Acme Corporation is an entertainment company and was a famous actor.",
    ) is None
    assert _full_person_name("Lovelace", "Lovelace was a mathematician.") is None


def test_domain_frequency_threshold_is_fixed_and_contextual():
    assert DOMAIN_MAX_ZIPF == 3.5
    freq = lambda _term: 3.5
    assert _domain_term_eligible("hypertension", "The patient had hypertension.", freq)
    assert not _domain_term_eligible("hypertension", "The patient had hypertension.", lambda _term: 3.51)
    assert not _domain_term_eligible("hypertension", "Hypertension affected her.", freq)


def test_acronyms_are_whole_tokens_and_roman_numerals_are_excluded():
    assert numeric_targets("NASA and AB-CD; IV was listed.")["phone_id_acronym"] == ["NASA"]
    assert numeric_targets("The identifier is AB-1234-CD.")["phone_id_acronym"] == ["AB-1234-CD"]


def test_entity_term_and_acronym_are_deduplicated_across_categories():
    article = lambda title: {"title": title}
    candidates = {
        "numbers": [], "dates_times": [], "currency": [],
        "names": [(article("Ada Lovelace"), "Ada Lovelace was a mathematician.", "Ada Lovelace", [])] * 2,
        "domain_terms": [(article("One"), "The patient had hypertension.", "hypertension", [])] * 2,
        "phone_id_acronym": [(article("Two"), "NASA launched it.", "NASA", [])] * 2,
    }
    unique, excluded = _dedupe_entity_candidates(candidates)
    assert [len(unique[key]) for key in ("names", "domain_terms", "phone_id_acronym")] == [1, 1, 1]
    assert excluded["names"] == excluded["domain_terms"] == excluded["phone_id_acronym"] == 1
