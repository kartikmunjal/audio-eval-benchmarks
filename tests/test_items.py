from dataclasses import asdict

import pytest

from sfbench.items import Item, generate_candidates, generate_rule_candidates
from sfbench.items.pronunciations import fold_token, item_tokens, lookup_tsv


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
