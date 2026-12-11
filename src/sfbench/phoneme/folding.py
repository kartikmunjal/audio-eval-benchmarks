"""Versioned IPA phone folding and phoneme error rate."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
import unicodedata

TABLE_PATH = Path(__file__).with_name("phone_fold_v1.json")


@lru_cache(maxsize=1)
def _table() -> dict:
    return json.loads(TABLE_PATH.read_text(encoding="utf-8"))


PHONE_FOLD_VERSION = _table()["version"]


def normalize_ipa(value: str) -> list[str]:
    """Map IPA to canonical phones, dropping the documented non-contrastive marks."""
    table = _table()
    text = unicodedata.normalize("NFC", value)
    text = "".join(char for char in text if char not in table["strip_characters"])
    for source, target in sorted(table["aliases"].items(), key=lambda item: len(item[0]), reverse=True):
        text = text.replace(source, target)
    compounds = sorted(table["compound_phones"], key=len, reverse=True)
    phones: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char.isspace() or char in "|·":
            index += 1
            continue
        match = next((phone for phone in compounds if text.startswith(phone, index)), None)
        if match:
            phones.append(match)
            index += len(match)
            continue
        if unicodedata.combining(char) and phones:
            phones[-1] += char
        else:
            phones.append(char)
        index += 1
    return phones


def _edit_distance(reference: list[str], hypothesis: list[str]) -> int:
    previous = list(range(len(hypothesis) + 1))
    for row, ref_phone in enumerate(reference, start=1):
        current = [row]
        for column, hyp_phone in enumerate(hypothesis, start=1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (ref_phone != hyp_phone),
            ))
        previous = current
    return previous[-1]


def phone_error_rate(reference: str, hypothesis: str) -> float:
    reference_phones = normalize_ipa(reference)
    hypothesis_phones = normalize_ipa(hypothesis)
    if not reference_phones:
        raise ValueError("reference IPA has no phones after normalization")
    return _edit_distance(reference_phones, hypothesis_phones) / len(reference_phones)


def minimum_variant_per(hypothesis: str, accepted_variants: list[str]) -> float:
    if not accepted_variants:
        raise ValueError("at least one accepted IPA variant is required")
    return min(phone_error_rate(reference, hypothesis) for reference in accepted_variants)
