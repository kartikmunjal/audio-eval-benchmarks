"""Training-data overlap checks against all frozen benchmark splits."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from sfbench.normalize.parser import entity_key
from .schema import Item, read_jsonl


@dataclass(frozen=True, slots=True)
class Overlap:
    line_number: int
    field_path: str
    training_text: str
    item_id: str
    benchmark_field: str


def _benchmark_strings(items: list[Item]) -> dict[str, tuple[str, str]]:
    folded: dict[str, tuple[str, str]] = {}
    for item in items:
        fields = [("written", item.written), ("value", item.value)]
        if item.category in {"names", "domain_terms"}:
            fields.append(("name_or_term", item.target_span))
        for field_name, value in fields:
            key = entity_key(value)
            if key:
                folded.setdefault(key, (item.id, field_name))
    return folded


def _string_fields(value: Any, path: str = "$") -> list[tuple[str, str]]:
    if isinstance(value, str):
        return [(path, value)]
    if isinstance(value, list):
        return [entry for index, child in enumerate(value) for entry in _string_fields(child, f"{path}[{index}]")]
    if isinstance(value, dict):
        return [entry for key, child in value.items() for entry in _string_fields(child, f"{path}.{key}")]
    return []


def find_training_overlaps(
    training_file: str | Path,
    dev_file: str | Path = "data/items/dev.jsonl",
    test_file: str | Path = "data/heldout/test.jsonl",
    natural_file: str | Path | None = "data/heldout/natural.jsonl",
) -> list[Overlap]:
    """Return exact/folded text overlaps with every frozen split."""
    frozen = read_jsonl(dev_file) + read_jsonl(test_file)
    if natural_file is not None:
        frozen += read_jsonl(natural_file)
    benchmark = _benchmark_strings(frozen)
    overlaps: list[Overlap] = []
    path = Path(training_file)
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                example = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            for field_path, text in _string_fields(example):
                match = benchmark.get(entity_key(text))
                if match:
                    overlaps.append(Overlap(line_number, field_path, text, match[0], match[1]))
    return overlaps


def check_training_overlaps(
    training_file: str | Path,
    dev_file: str | Path = "data/items/dev.jsonl",
    test_file: str | Path = "data/heldout/test.jsonl",
    natural_file: str | Path | None = "data/heldout/natural.jsonl",
) -> list[Overlap]:
    """Print the overlap check and fail if any frozen benchmark text appears."""
    overlaps = find_training_overlaps(training_file, dev_file, test_file, natural_file)
    if overlaps:
        print(f"FAIL: {len(overlaps)} training text overlap(s) with the frozen benchmark:")
        for overlap in overlaps:
            print(f"line {overlap.line_number} {overlap.field_path}: item={overlap.item_id} "
                  f"benchmark_field={overlap.benchmark_field} text={overlap.training_text!r}")
    else:
        print("PASS: no training text overlaps with frozen dev, test, or natural items.")
    return overlaps


def check_natural_against_controlled(
    natural_file: str | Path = "data/heldout/natural.jsonl",
    dev_file: str | Path = "data/items/dev.jsonl",
    test_file: str | Path = "data/heldout/test.jsonl",
) -> list[Overlap]:
    """Evaluate natural text overlap against the controlled dev/test items."""
    controlled = _benchmark_strings(read_jsonl(dev_file) + read_jsonl(test_file))
    overlaps: list[Overlap] = []
    path = Path(natural_file)
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            example = json.loads(line)
            for field_path, text in _string_fields(example):
                match = controlled.get(entity_key(text))
                if match:
                    overlaps.append(Overlap(line_number, field_path, text, match[0], match[1]))
    if overlaps:
        print(f"FAIL: {len(overlaps)} natural text overlap(s) with controlled items:")
        for overlap in overlaps:
            print(f"line {overlap.line_number} {overlap.field_path}: item={overlap.item_id} "
                  f"controlled_field={overlap.benchmark_field} text={overlap.training_text!r}")
    else:
        print("PASS: no natural text overlaps with controlled dev or test items.")
    return overlaps
