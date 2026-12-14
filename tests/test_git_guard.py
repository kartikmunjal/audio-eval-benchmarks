from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from sfbench.git_guard import ensure_clean_git_tree


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


def _repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    _git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "tracked.txt").write_text("clean\n", encoding="utf-8")
    _git(tmp_path, "add", "tracked.txt")
    _git(tmp_path, "commit", "-qm", "initial")
    return tmp_path


def test_clean_tree_is_allowed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    assert ensure_clean_git_tree(root=root) is True


def test_official_result_refuses_and_prints_dirty_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(tmp_path)
    (root / "tracked.txt").write_text("modified\n", encoding="utf-8")
    (root / "new.txt").write_text("untracked\n", encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        ensure_clean_git_tree(root=root)

    assert exc.value.code == 2
    output = capsys.readouterr().err
    assert "tracked.txt" in output
    assert "new.txt" in output


def test_dirty_smoke_requires_and_reports_override(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(tmp_path)
    (root / "new.txt").write_text("untracked\n", encoding="utf-8")

    clean = ensure_clean_git_tree(root=root, allow_dirty=True, smoke=True)

    assert clean is False
    output = capsys.readouterr().out
    assert "DIRTY: not an official result" in output
    assert "new.txt" in output


def test_dirty_override_is_rejected_for_official_results(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "new.txt").write_text("untracked\n", encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        ensure_clean_git_tree(root=root, allow_dirty=True, smoke=False)

    assert exc.value.code == 2
