"""Lookup word pronunciations in pinned WikiPron TSV data."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Iterable

TOKEN_PATTERN = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)


def fold_token(token: str) -> str:
    """Casefold and remove diacritics for WikiPron lookup."""
    decomposed = unicodedata.normalize("NFKD", token.replace("’", "'")).casefold()
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def item_tokens(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text)


def lookup_tsv(token: str, tsv_path: str | Path) -> list[str]:
    """Return unique IPA values for a folded token in a two-column TSV."""
    return lookup_many_tsv([token], tsv_path).get(fold_token(token), [])


def lookup_many_tsv(tokens: Iterable[str], tsv_path: str | Path) -> dict[str, list[str]]:
    """Scan a TSV once and return matching IPA variants keyed by folded word."""
    requested = {fold_token(token) for token in tokens}
    pronunciations: dict[str, dict[str, None]] = {token: {} for token in requested}
    with Path(tsv_path).open(encoding="utf-8") as stream:
        for line in stream:
            word, separator, ipa = line.rstrip("\r\n").partition("\t")
            folded = fold_token(word) if separator else ""
            if folded in pronunciations:
                pronunciations[folded][ipa] = None
    return {token: list(variants) for token, variants in pronunciations.items()}


def english_sources(source_dir: str | Path) -> list[Path]:
    directory = Path(source_dir)
    return [directory / name for name in ("eng_latn_us_broad.tsv", "eng_latn_uk_broad.tsv")]


def source_language_sources(source_dir: str | Path) -> list[Path]:
    directory = Path(source_dir)
    return sorted(path for path in directory.glob("*_broad.tsv") if not path.name.startswith("eng_"))


def unique_variants(paths: Iterable[Path], token: str) -> list[str]:
    return list(dict.fromkeys(ipa for path in paths for ipa in lookup_tsv(token, path)))
