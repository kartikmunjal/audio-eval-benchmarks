from dataclasses import asdict

import pytest

from sfbench.items import Item, generate_candidates, generate_rule_candidates
from sfbench.items.natural_labels import numeric_targets, parse_natural_target, word_count
from sfbench.items.pronunciations import (
    ARPABET_TO_IPA,
    arpabet_to_ipa,
    fold_token,
    item_tokens,
    load_cmudict,
    lookup_tsv,
    merge_pronunciations,
)
from sfbench.phoneme import (
    PHONE_FOLD_VERSION,
    minimum_variant_per,
    normalize_ipa,
    phone_error_rate,
)
from sfbench.phoneme.scoring import balanced_accuracy, select_tau


def test_schema_validates_target_span_and_unassigned_split() -> None:
    item = Item(
        id="numbers-0001",
        category="numbers",
        written="Read 12 aloud.",
        target_span="12",
        value="12",
        accepted_spoken=["twelve"],
    )
    assert item.split is None
    assert item.reviewed is False
    with pytest.raises(ValueError, match="substring"):
        Item(
            id="numbers-0002",
            category="numbers",
            written="Read 12 aloud.",
            target_span="13",
            value="13",
            accepted_spoken=["thirteen"],
        )


def test_natural_items_require_wikipedia_revision_provenance() -> None:
    item = Item(
        id="natural-numbers-0001", category="numbers", written="The group recorded 42 samples in 2020.",
        target_span="42", value="42", accepted_spoken=["forty-two"], split="natural",
        source="wikipedia", reviewed=False, article_title="Example", revision_id="123456",
    )
    assert item.split == "natural"
    with pytest.raises(ValueError, match="revision id"):
        Item(
            id="natural-numbers-0002", category="numbers", written="There were 42 samples in the report.",
            target_span="42", value="42", accepted_spoken=["forty-two"], split="natural",
            source="wikipedia", reviewed=False,
        )


def test_natural_written_form_parser_is_standalone_and_canonical() -> None:
    assert parse_natural_target("numbers", "1,250.50") == ("1250.5", ["one thousand two hundred fifty point five zero"])
    assert parse_natural_target("dates_times", "May 15, 2020") == (
        "2020-05-15", ["May fifteen two thousand twenty"]
    )
    assert parse_natural_target("currency", "$12.50") == ("12.50 USD", ["twelve dollars and fifty cents"])
    found = numeric_targets("It cost $12.50 on May 15, 2020, according to NASA.")
    assert found["currency"] == ["$12.50"]
    assert found["dates_times"] == ["May 15, 2020"]
    assert found["phone_id_acronym"] == ["NASA"]
    assert word_count("This sentence has exactly seven ordinary words here.") == 8


def test_rule_generator_is_deterministic_for_fixed_seed() -> None:
    for category in ("numbers", "dates_times", "currency", "phone_id_acronym"):
        first = [asdict(item) for item in generate_rule_candidates(category, seed=73)]
        second = [asdict(item) for item in generate_rule_candidates(category, seed=73)]
        assert first == second


def test_all_candidate_written_strings_are_unique() -> None:
    items = generate_candidates()
    written = [item.written for item in items]
    assert len(written) == len(set(written))


def test_candidate_sources_and_splits_are_unassigned() -> None:
    items = generate_candidates()
    counts = {category: sum(item.category == category for item in items) for category in Item.CATEGORIES}
    assert all(120 <= count <= 130 for count in counts.values())
    assert all(item.split is None and item.reviewed is False for item in items)
    assert all(item.source == "drafted" for item in items if item.category in {"names", "domain_terms"})
    assert all(item.source == "rule" for item in items if item.category not in {"names", "domain_terms"})


def test_wikipron_lookup_folds_case_diacritics_and_apostrophes(tmp_path) -> None:
    source = tmp_path / "test.tsv"
    source.write_text("Élodie\te l o d i\nO'Shaughnessy\toʊ ʃɔːnəsi\n", encoding="utf-8")
    assert fold_token("ÉLODIE") == fold_token("elodie")
    assert lookup_tsv("elodie", source) == ["e l o d i"]
    assert lookup_tsv("O’Shaughnessy", source) == ["oʊ ʃɔːnəsi"]
    assert item_tokens("Élodie O’Shaughnessy") == ["Élodie", "O’Shaughnessy"]


def test_arpabet_to_ipa_maps_phones_and_primary_secondary_stress() -> None:
    assert arpabet_to_ipa("K AE1 T") == "ˈkæt"
    assert arpabet_to_ipa("B AH0 N AH2") == "bəˌnʌ"
    assert arpabet_to_ipa("ER0") == "ɚ"
    with pytest.raises(ValueError, match="unsupported ARPABET phone"):
        arpabet_to_ipa("K XX1")


def test_arpabet_phone_inventory_has_explicit_ipa_mapping() -> None:
    expected = {
        "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ",
        "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "EH": "ɛ", "ER": "ɝ",
        "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ", "IY": "i",
        "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ",
        "OW": "oʊ", "OY": "ɔɪ", "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ",
        "T": "t", "TH": "θ", "UH": "ʊ", "UW": "u", "V": "v", "W": "w",
        "Y": "j", "Z": "z", "ZH": "ʒ",
    }
    assert ARPABET_TO_IPA == expected
    assert {phone: arpabet_to_ipa(phone) for phone in expected} == expected


def test_cmudict_loader_keeps_numbered_variants_and_ignores_comments(tmp_path) -> None:
    source = tmp_path / "cmudict.dict"
    source.write_text("word W ER1 D # name\nword(2) W ER0 D\n", encoding="utf-8")
    assert load_cmudict(source)["word"] == ["ˈwɝd", "wɚd"]


def test_wikipron_and_cmudict_merge_keeps_all_variants_and_provenance() -> None:
    source, variants, variant_sources = merge_pronunciations(
        ["ˈkæt", "ˈdɔɡ"], ["ˈkæt", "ˈkɑt"]
    )
    assert source == "both"
    assert variants == ["ˈkæt", "ˈdɔɡ", "ˈkɑt"]
    assert variant_sources == ["both", "wikipron", "cmudict"]
    assert merge_pronunciations([], ["ˈkæt"])[0] == "cmudict"
    assert merge_pronunciations([], [])[0] == "none"


def test_phone_fold_v1_maps_stress_length_ties_and_rhotic_aliases() -> None:
    assert PHONE_FOLD_VERSION == "1.0.0"
    assert normalize_ipa("ˈt͡ʃɹː") == ["tʃ", "r"]
    assert normalize_ipa("d͜ʒ") == ["dʒ"]
    assert normalize_ipa("ɚ") == normalize_ipa("ər")
    assert normalize_ipa("ɝ") == normalize_ipa("ɜr")
    assert normalize_ipa("ɡ ɫ") == ["g", "l"]
    assert phone_error_rate("ˈkæt", "kæt") == 0


def test_minimum_variant_per_selects_best_accepted_pronunciation() -> None:
    assert minimum_variant_per("kæt", ["kɛt", "ˈkætː"]) == 0
    assert minimum_variant_per("kæt", ["kɛt"]) > 0


def test_tau_selection_maximizes_calibration_balanced_accuracy() -> None:
    rows = [
        {"positive_per": 0.0, "negative_per": 0.5},
        {"positive_per": 0.2, "negative_per": 0.2},
    ]
    tau, balanced, positive, negative = select_tau(rows)
    assert tau == 0.0
    assert (balanced, positive, negative) == balanced_accuracy(rows, tau)
