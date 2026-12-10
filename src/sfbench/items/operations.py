"""Commands that validate or inspect the reviewed item set."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import random

from sfbench.normalize.parser import normalize_transcript, score_transcript
from .schema import Item, read_jsonl, write_jsonl

FROZEN_SEED = 20261209
MIN_REVIEWED_PER_CATEGORY = 90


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


def freeze_reviewed_items(
    source: str | Path,
    dev_path: str | Path,
    test_path: str | Path,
    fingerprint_path: str | Path,
    *,
    seed: int = FROZEN_SEED,
) -> tuple[str, Counter[str], Counter[str]]:
    """Validate, stratify, and freeze reviewed items deterministically."""
    items = validate_reviewed_items(source)
    if print_selfcheck(items):
        raise ValueError("refusing to freeze because items selfcheck failed")
    reviewed = [item for item in items if item.reviewed]
    counts = Counter(item.category for item in reviewed)
    below_minimum = [category for category in sorted(Item.CATEGORIES)
                     if counts[category] < MIN_REVIEWED_PER_CATEGORY]
    if below_minimum:
        detail = ", ".join(f"{category}={counts[category]}" for category in below_minimum)
        raise ValueError(f"refusing to freeze: fewer than {MIN_REVIEWED_PER_CATEGORY} reviewed items per category ({detail})")

    rng = random.Random(seed)
    assigned: dict[str, str] = {}
    for category in sorted(Item.CATEGORIES):
        category_items = sorted((item for item in reviewed if item.category == category), key=lambda item: item.id)
        shuffled_ids = [item.id for item in category_items]
        rng.shuffle(shuffled_ids)
        dev_count = int(len(shuffled_ids) * 0.4 + 0.5)
        assigned.update({item_id: "dev" for item_id in shuffled_ids[:dev_count]})
        assigned.update({item_id: "test" for item_id in shuffled_ids[dev_count:]})

    frozen = sorted((replace(item, split=assigned[item.id]) for item in reviewed), key=lambda item: item.id)
    dev_items = [item for item in frozen if item.split == "dev"]
    test_items = [item for item in frozen if item.split == "test"]
    canonical = json.dumps([asdict(item) for item in frozen], ensure_ascii=False,
                           sort_keys=True, separators=(",", ":")).encode("utf-8")
    fingerprint = hashlib.sha256(canonical).hexdigest()
    write_jsonl(dev_items, dev_path)
    write_jsonl(test_items, test_path)
    fingerprint_file = Path(fingerprint_path)
    fingerprint_file.parent.mkdir(parents=True, exist_ok=True)
    fingerprint_file.write_text(fingerprint + "\n", encoding="utf-8")
    dev_counts = Counter(item.category for item in dev_items)
    test_counts = Counter(item.category for item in test_items)
    print(f"Frozen fingerprint: {fingerprint}")
    print("category: reviewed, dev, test")
    for category in sorted(Item.CATEGORIES):
        print(f"{category}: {counts[category]}, {dev_counts[category]}, {test_counts[category]}")
    return fingerprint, dev_counts, test_counts
