"""Guarded entry point for future model training runs."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from sfbench.items.overlap import check_training_overlaps

_Result = TypeVar("_Result")


def run_with_overlap_check(
    training_file: str | Path,
    run: Callable[[], _Result],
    *,
    dev_file: str | Path = "data/items/dev.jsonl",
    test_file: str | Path = "data/heldout/test.jsonl",
    natural_file: str | Path | None = "data/heldout/natural.jsonl",
) -> _Result:
    """Reject benchmark contamination before invoking a training pipeline."""
    overlaps = check_training_overlaps(training_file, dev_file, test_file, natural_file)
    if overlaps:
        raise ValueError("training stopped because frozen benchmark overlap was found")
    return run()
