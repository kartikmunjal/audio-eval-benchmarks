"""Statistical evaluator interface and item-tag sensitivity helpers."""

from typing import Any

from .tagged import print_tagged_item_summary, read_item_tags, tagged_item_summary

__all__ = ["paired_bootstrap", "evaluate_slices", "print_tagged_item_summary", "read_item_tags", "tagged_item_summary"]


def paired_bootstrap(*args: Any, **kwargs: Any) -> Any:
    """Interface placeholder for the external paired bootstrap evaluator."""
    raise NotImplementedError("Paired bootstrap is provided by the external evaluator package")


def evaluate_slices(*args: Any, **kwargs: Any) -> Any:
    """Interface placeholder for the external slice evaluator."""
    raise NotImplementedError("Slice evaluation is provided by the external evaluator package")
