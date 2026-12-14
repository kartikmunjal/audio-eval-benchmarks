"""Refuse official result generation from a modified checkout."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def ensure_clean_git_tree(
    *,
    root: str | Path = PROJECT_ROOT,
    allow_dirty: bool = False,
    smoke: bool = False,
) -> bool:
    """Exit on dirty official runs; return False for explicitly allowed smoke dirt."""
    if allow_dirty and not smoke:
        print("--allow-dirty is available only for smoke runs.", file=sys.stderr)
        raise SystemExit(2)
    result = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=Path(root), check=True, capture_output=True, text=True,
    )
    dirty_lines = [line for line in result.stdout.splitlines() if line]
    if allow_dirty and smoke:
        print("DIRTY: not an official result")
        if dirty_lines:
            print("Dirty files:")
            for line in dirty_lines:
                print(f"  {line}")
        return not dirty_lines
    if dirty_lines:
        print("Refusing to run an official result script on a dirty git tree.", file=sys.stderr)
        print("Dirty files:", file=sys.stderr)
        for line in dirty_lines:
            print(f"  {line}", file=sys.stderr)
        raise SystemExit(2)
    return True
