"""Scoring utilities for independently verified normalizer cases."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any

from sfbench.items.schema import Item
from .parser import _currency_values_in_transcript, _phone_equal, entity_key, normalize_transcript, score_transcript

REQUIRED_FIELDS = {"case_id", "item_id", "transcript", "proposed_value", "expected_pass", "checked", "exclude", "author"}
OPTIONAL_FIELDS = {"exclude_reason", "note", "original_proposed_value", "verifier"}
VALUE_CATEGORIES = {"numbers", "dates_times", "currency", "phone_id_acronym"}


def read_cases(path: str | Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    seen: set[str] = set()
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
                if not isinstance(case, dict) or not REQUIRED_FIELDS <= set(case) or set(case) - REQUIRED_FIELDS - OPTIONAL_FIELDS:
                    raise ValueError(f"case fields must include {sorted(REQUIRED_FIELDS)} and only optional {sorted(OPTIONAL_FIELDS)}")
                for key in ("case_id", "item_id", "transcript", "proposed_value", "author"):
                    if not isinstance(case[key], str) or not case[key].strip():
                        raise ValueError(f"{key} must be a non-empty string")
                for key in ("expected_pass", "checked", "exclude"):
                    if not isinstance(case[key], bool):
                        raise ValueError(f"{key} must be a boolean")
                for key in OPTIONAL_FIELDS & set(case):
                    if not isinstance(case[key], str):
                        raise ValueError(f"{key} must be a string")
                if case["checked"] and (not case.get("verifier") or not case["verifier"].strip()):
                    raise ValueError("checked cases must include a non-empty verifier")
                if case["case_id"] in seen:
                    raise ValueError(f"duplicate case_id: {case['case_id']}")
                seen.add(case["case_id"])
                cases.append(case)
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return cases


def _values_equal(parsed: str | None, proposed: str, category: str) -> bool:
    if parsed is None:
        return False
    if category in {"names", "domain_terms"}:
        return parsed == entity_key(proposed)
    if category == "numbers":
        from decimal import Decimal, InvalidOperation
        try:
            return Decimal(parsed.replace(",", "")) == Decimal(proposed.replace(",", ""))
        except InvalidOperation:
            return False
    if category == "currency":
        import re
        left = re.fullmatch(r"([\d.,]+)\s+([A-Z]{3})", parsed, re.I)
        right = re.fullmatch(r"([\d.,]+)\s+([A-Z]{3})", proposed, re.I)
        if not left or not right or left.group(2).upper() != right.group(2).upper():
            return False
        from decimal import Decimal, InvalidOperation
        try:
            return Decimal(left.group(1).replace(",", "")) == Decimal(right.group(1).replace(",", ""))
        except InvalidOperation:
            return False
    if category == "phone_id_acronym":
        import re
        if "+" in parsed or "+" in proposed or "ext" in parsed.casefold() or "ext" in proposed.casefold():
            return _phone_equal(parsed, proposed)
        normalize_code = lambda value: re.sub(r"[^A-Z0-9&]", "", re.sub(r"\band\b", "&", value, flags=re.I).upper())
        return normalize_code(parsed) == normalize_code(proposed)
    return parsed == proposed


def validate_cases(cases_path: str | Path, reviewed_items: list[Item],
                   categories: set[str] | None = None,
                   minimum_per_category: int = 20) -> bool:
    """Score checked, non-excluded cases against their expected outcomes."""
    items_by_id = {item.id: item for item in reviewed_items}
    cases = read_cases(cases_path)
    usable: dict[str, list[dict[str, Any]]] = defaultdict(list)
    skipped: Counter[str] = Counter()
    for case in cases:
        item = items_by_id.get(case["item_id"])
        if not case["exclude"] and (item is None or not item.reviewed):
            raise ValueError(f"case {case['case_id']} references unknown or unreviewed item id {case['item_id']!r}")
        if item is None:
            continue
        if categories is not None and item.category not in categories:
            continue
        if case["exclude"] or not case["checked"]:
            skipped[item.category] += 1
            continue
        usable[item.category].append(case)

    outcomes: dict[str, Counter[str]] = defaultdict(Counter)
    errors: Counter[str] = Counter()
    disagreements: list[str] = []
    for category, category_cases in usable.items():
        for case in category_cases:
            item = items_by_id[case["item_id"]]
            actual = score_transcript(case["transcript"], item)
            parsed = normalize_transcript(case["transcript"], item)
            value_match = (not case["expected_pass"] or category not in VALUE_CATEGORIES
                           or (any(_values_equal(candidate, case["proposed_value"], category)
                                   for candidate in _currency_values_in_transcript(case["transcript"]))
                               if category == "currency"
                               else _values_equal(parsed, case["proposed_value"], category)))
            agrees = actual == case["expected_pass"] and value_match
            if agrees:
                outcomes[category]["passes"] += 1
            else:
                outcomes[category]["fails"] += 1
                errors[category] += 2 if actual and not case["expected_pass"] else 1
                disagreements.append(f"{case['case_id']} ({category}): scorer={actual}; expected_pass={case['expected_pass']}; parsed={parsed!r}; proposed_value={case['proposed_value']!r}")
            if actual and not case["expected_pass"]:
                outcomes[category]["false_passes"] += 1
            if not actual and case["expected_pass"]:
                outcomes[category]["false_fails"] += 1

    passed = True
    print("Normalizer verified-case agreement:")
    report_categories = sorted(categories if categories is not None else Item.CATEGORIES)
    for category in report_categories:
        count = len(usable[category])
        if count < minimum_per_category:
            passed = False
        agreement = max(0.0, 100.0 * (count - errors[category]) / count) if count else 0.0
        gate = count >= minimum_per_category and agreement >= 95.0
        passed &= gate
        stats = outcomes[category]
        print(f"{category}: {agreement:.2f}% ({count} usable; passes={stats['passes']}, fails={stats['fails']}, false_passes={stats['false_passes']}, false_fails={stats['false_fails']}, skipped={skipped[category]}), {'PASS' if gate else 'FAIL'}")
    total = sum(map(len, usable.values()))
    weighted_errors = sum(errors.values())
    pooled = max(0.0, 100.0 * (total - weighted_errors) / total) if total else 0.0
    pooled_gate = total > 0 and pooled >= 98.0
    passed &= pooled_gate
    print(f"pooled: {pooled:.2f}% ({total} usable), {'PASS' if pooled_gate else 'FAIL'}")
    print("Disagreements:")
    print("\n".join(disagreements) if disagreements else "none")
    print(f"Overall gate: {'PASS' if passed else 'FAIL'}")
    return passed
