"""Statistical evaluator interface supplied by an external package."""

from typing import Any


def paired_bootstrap(*args: Any, **kwargs: Any) -> Any:
    """Interface placeholder for the external paired bootstrap evaluator."""
    raise NotImplementedError("Paired bootstrap is provided by the external evaluator package")


def evaluate_slices(*args: Any, **kwargs: Any) -> Any:
    """Interface placeholder for the external slice evaluator."""
    raise NotImplementedError("Slice evaluation is provided by the external evaluator package")
