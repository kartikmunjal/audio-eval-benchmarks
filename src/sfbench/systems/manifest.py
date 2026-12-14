"""Hash verification for locally stored inference model assets."""

from __future__ import annotations

import hashlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = PROJECT_ROOT / "docs" / "MODELS.md"


def read_model_hashes(manifest_path: str | Path = DEFAULT_MANIFEST) -> dict[str, str]:
    """Read path-to-SHA256 entries from the model inventory table."""
    hashes: dict[str, str] = {}
    for line in Path(manifest_path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4 or cells[0].casefold() in {"file", "---"} or set(cells[0]) <= {"-", ":"}:
            continue
        path, _source, _revision, digest = (cell.strip("`") for cell in cells[:4])
        if len(digest) == 64 and all(char in "0123456789abcdefABCDEF" for char in digest):
            hashes[path] = digest.casefold()
    return hashes


def listed_model_files(directory: str | Path, *, manifest_path: str | Path = DEFAULT_MANIFEST) -> list[Path]:
    """Return files beneath a model directory that have inventory entries."""
    root = PROJECT_ROOT.resolve()
    folder = Path(directory).resolve()
    try:
        prefix = folder.relative_to(root).as_posix().rstrip("/") + "/"
    except ValueError as exc:
        raise ValueError(f"model directory is outside the project: {folder}") from exc
    return [root / relative for relative in sorted(read_model_hashes(manifest_path))
            if relative.startswith(prefix)]


def verify_model_files(
    files: list[str | Path],
    *,
    manifest_path: str | Path = DEFAULT_MANIFEST,
    project_root: str | Path = PROJECT_ROOT,
) -> None:
    """Raise before inference when a requested local model asset is unlisted or changed."""
    manifest = read_model_hashes(manifest_path)
    root = Path(project_root).resolve()
    for path_value in files:
        path = Path(path_value).resolve()
        try:
            relative_path = path.relative_to(root).as_posix()
        except ValueError as exc:
            raise ValueError(f"model asset is outside the project and cannot be verified: {path}") from exc
        if relative_path not in manifest:
            raise ValueError(f"model asset is missing from {manifest_path}: {relative_path}")
        if not path.is_file():
            raise FileNotFoundError(f"model asset does not exist: {path}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != manifest[relative_path]:
            raise ValueError(
                f"model SHA256 mismatch for {relative_path}: expected {manifest[relative_path]}, got {digest}"
            )
