"""Commands that validate or inspect the reviewed item set."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from sfbench.normalize.parser import normalize_transcript, score_transcript
from .schema import Item, read_jsonl


def validate_reviewed_items(path: str | Path) -> list[Item]:
    """Validate the reviewed file and return its records."""
    items = read_jsonl(path)
    ids = [item.id for item in items]
    written = [item.written for item in items]
    if len(ids) != len(set(ids)):
        duplicates = sorted(value for value, count in Counter(ids).items() if count > 1)
        raise ValueError(f"duplicate item ids: {', '.join(duplicates)}")
    if len(written) != len(set(written)):
        duplicates = sorted(value for value, count in Counter(written).items() if count > 1)
        raise ValueError(f"duplicate written strings: {', '.join(duplicates)}")
    for item in items:
        if item.reviewed and (not item.accepted_spoken or not item.value.strip()):
            raise ValueError(f"reviewed item {item.id} must have a value and accepted_spoken forms")
    return items


def print_reviewed_counts(items: list[Item]) -> None:
    counts = Counter(item.category for item in items if item.reviewed)
    print("Reviewed item counts:")
    for category in sorted(Item.CATEGORIES):
        print(f"{category}: {counts[category]}")
    print(f"total: {sum(counts.values())}")


def print_selfcheck(items: list[Item]) -> int:
    failures = 0
    checked_forms = 0
    for item in items:
        if not item.reviewed:
            continue
        if item.category in {"names", "domain_terms"}:
            continue
        if item.category == "phone_id_acronym" and not any(char.isdigit() for char in item.target_span):
            continue
        for form in item.accepted_spoken:
            checked_forms += 1
            if not score_transcript(form, item):
                failures += 1
                parsed = normalize_transcript(form, item)
                print(f"FAIL {item.id}: form={form!r}; parsed={parsed!r}; expected={item.value!r}")
    print(f"Selfcheck: {failures} failure(s) across {checked_forms} accepted form(s).")
    return failures
