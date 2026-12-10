"""Per-category summaries with optional exclusion of tagged items."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
from typing import Mapping

from sfbench.items.schema import Item

TRAINED_CATEGORIES = ("names", "domain_terms", "numbers", "dates_times", "currency")


def read_item_tags(path: str | Path, *, include_proposed: bool = True) -> dict[str, set[str]]:
    tags: dict[str, set[str]] = defaultdict(set)
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict) or not isinstance(row.get("item_id"), str):
                    raise ValueError("each tag row must have a string item_id")
                if not isinstance(row.get("tag"), str) or not row["tag"].strip():
                    raise ValueError("each tag row must have a non-empty tag")
                if not isinstance(row.get("reason"), str) or not row["reason"].strip():
                    raise ValueError("each tag row must have a non-empty reason")
                if "proposed" in row and not isinstance(row["proposed"], bool):
                    raise ValueError("proposed must be a boolean")
                if row.get("proposed", False) and not include_proposed:
                    continue
                tags[row["item_id"]].add(row["tag"])
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return dict(tags)


def tagged_item_summary(
    item_scores: Mapping[str, float],
    items: list[Item],
    tags_path: str | Path = "data/items/item_tags.jsonl",
    *,
    include_proposed: bool = True,
) -> dict[str, object]:
    """Summarize scored items across all items and with tagged items omitted."""
    tags = read_item_tags(tags_path, include_proposed=include_proposed)
    by_category: dict[str, list[float]] = defaultdict(list)
    untagged_by_category: dict[str, list[float]] = defaultdict(list)
    tagged_by_category: dict[str, list[float]] = defaultdict(list)
    missing = []
    for item in items:
        if item.id not in item_scores:
            missing.append(item.id)
            continue
        score = float(item_scores[item.id])
        by_category[item.category].append(score)
        if tags.get(item.id):
            tagged_by_category[item.category].append(score)
        else:
            untagged_by_category[item.category].append(score)

    def summarize(values: dict[str, list[float]]) -> dict[str, float]:
        return {category: mean(scores) for category, scores in sorted(values.items()) if scores}

    all_means = summarize(by_category)
    without_tagged = summarize(untagged_by_category)
    tagged_means = summarize(tagged_by_category)
    included_trained = [without_tagged[category] for category in TRAINED_CATEGORIES if category in without_tagged]
    all_trained = [all_means[category] for category in TRAINED_CATEGORIES if category in all_means]
    return {
        "all_items": all_means,
        "without_tagged_items": without_tagged,
        "tagged_items": tagged_means,
        "macro_trained_all_items": mean(all_trained) if all_trained else None,
        "macro_trained_without_tagged_items": mean(included_trained) if included_trained else None,
        "tagged_item_count": sum(bool(tags.get(item.id)) for item in items if item.id in item_scores),
        "include_proposed_tags": include_proposed,
        "missing_score_item_ids": missing,
    }


def print_tagged_item_summary(summary: Mapping[str, object]) -> None:
    """Print all-item and tagged-item-excluded summaries side by side."""
    all_items = summary["all_items"]
    without = summary["without_tagged_items"]
    assert isinstance(all_items, dict) and isinstance(without, dict)
    print("category: all items, without tagged items")
    for category in sorted(set(all_items) | set(without)):
        left = f"{all_items[category]:.4f}" if category in all_items else "n/a"
        right = f"{without[category]:.4f}" if category in without else "n/a"
        print(f"{category}: {left}, {right}")
    print(f"macro trained: {summary['macro_trained_all_items']}, {summary['macro_trained_without_tagged_items']}")
