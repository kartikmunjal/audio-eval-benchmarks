"""Scoring utilities for human-checked normalizer cases."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any

from sfbench.items.schema import Item
from .parser import entity_key, normalize_transcript, score_transcript

CASE_FIELDS = {"case_id", "item_id", "transcript", "proposed_value", "checked", "author"}


def read_cases(path: str | Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    seen: set[str] = set()
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
                if not isinstance(case, dict) or set(case) != CASE_FIELDS:
                    raise ValueError(f"case fields must be exactly {sorted(CASE_FIELDS)}")
                if not all(isinstance(case[key], str) and case[key].strip()
                           for key in ("case_id", "item_id", "transcript", "proposed_value", "author")):
                    raise ValueError("case_id, item_id, transcript, proposed_value, and author must be non-empty strings")
                if not isinstance(case["checked"], bool):
                    raise ValueError("checked must be a boolean")
                if case["case_id"] in seen:
                    raise ValueError(f"duplicate case_id: {case['case_id']}")
                seen.add(case["case_id"])
                cases.append(case)
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return cases


def validate_cases(cases_path: str | Path, reviewed_items: list[Item]) -> bool:
    """Score checked cases against proposed values and preregistered gates."""
    items_by_id = {item.id: item for item in reviewed_items}
    cases = read_cases(cases_path)
    checked_by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        if case["item_id"] not in items_by_id:
            raise ValueError(f"case {case['case_id']} references unknown item id {case['item_id']!r}")
        item = items_by_id[case["item_id"]]
        if not item.reviewed:
            raise ValueError(f"case {case['case_id']} references unreviewed item id {item.id!r}")
        if case["checked"]:
            checked_by_category[item.category].append(case)

    counts = {category: len(checked_by_category[category]) for category in Item.CATEGORIES}
    below_gate = [category for category, count in counts.items() if count < 20]
    if below_gate:
        raise ValueError("refusing to score: fewer than 20 checked cases in " + ", ".join(sorted(below_gate)))

    raw_counts: Counter[str] = Counter()
    weighted_errors: Counter[str] = Counter()
    disagreements: list[str] = []
    for category, category_cases in checked_by_category.items():
        for case in category_cases:
            item = items_by_id[case["item_id"]]
            parsed = normalize_transcript(case["transcript"], item)
            expected = entity_key(case["proposed_value"]) if category in {"names", "domain_terms"} else case["proposed_value"]
            matches_proposed = parsed == expected
            false_pass = score_transcript(case["transcript"], item) and not matches_proposed
            raw_counts[category] += 1
            if not matches_proposed:
                weighted_errors[category] += 2 if false_pass else 1
                label = "false pass, counted as two errors" if false_pass else "disagreement"
                disagreements.append(
                    f"{case['case_id']} ({category}): {label}; transcript={case['transcript']!r}; "
                    f"parsed={parsed!r}; proposed_value={case['proposed_value']!r}; item_value={item.value!r}"
                )

    passed = True
    print("Normalizer checked-case agreement:")
    for category in sorted(Item.CATEGORIES):
        count = raw_counts[category]
        agreement = max(0.0, 100.0 * (count - weighted_errors[category]) / count)
        gate = agreement >= 95.0
        passed &= gate
        print(f"{category}: {agreement:.2f}% ({count} checked), {'PASS' if gate else 'FAIL'}")
    total = sum(raw_counts.values())
    pooled_errors = sum(weighted_errors.values())
    pooled_agreement = max(0.0, 100.0 * (total - pooled_errors) / total)
    pooled_gate = pooled_agreement >= 98.0
    passed &= pooled_gate
    print(f"pooled: {pooled_agreement:.2f}% ({total} checked), {'PASS' if pooled_gate else 'FAIL'}")
    print("Disagreements:")
    if disagreements:
        for disagreement in disagreements:
            print(disagreement)
    else:
        print("none")
    print(f"Overall gate: {'PASS' if passed else 'FAIL'}")
    return passed
