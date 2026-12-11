"""Lookup word pronunciations in pinned WikiPron TSV data."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Iterable

TOKEN_PATTERN = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)

# Standard CMUdict ARPABET phone inventory. Stress is parsed separately below.
ARPABET_TO_IPA = {
    "AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ",
    "AY": "aɪ", "B": "b", "CH": "tʃ", "D": "d", "DH": "ð",
    "EH": "ɛ", "ER": "ɝ", "EY": "eɪ", "F": "f", "G": "ɡ",
    "HH": "h", "IH": "ɪ", "IY": "i", "JH": "dʒ", "K": "k",
    "L": "l", "M": "m", "N": "n", "NG": "ŋ", "OW": "oʊ",
    "OY": "ɔɪ", "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ",
    "T": "t", "TH": "θ", "UH": "ʊ", "UW": "u", "V": "v",
    "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ",
}
VOWEL_PHONES = frozenset({
    "AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW",
})
ONSET_CLUSTERS = frozenset("""
B BR BL CH D DR DW DH F FL FR G GL GR HH JH K KL KR L M N P PL PR R S SC
SH SL SM SN SP SPH SPL SPR ST STR SW T TH TR TW V W WH Y Z ZH SK SCR SKL SKR
SKW SL SP SPL SPR ST STR SHR THR TR TW
""".split())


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


def arpabet_to_ipa(pronunciation: str | Iterable[str]) -> str:
    """Convert CMUdict phones and place stress before each syllable onset."""
    phones = pronunciation.split() if isinstance(pronunciation, str) else list(pronunciation)
    parsed: list[tuple[str, str | None]] = []
    for phone in phones:
        match = re.fullmatch(r"([A-Z]+)([012])?", phone)
        if not match:
            raise ValueError(f"invalid CMUdict phone: {phone!r}")
        base, stress = match.groups()
        if base not in ARPABET_TO_IPA:
            raise ValueError(f"unsupported ARPABET phone: {base!r}")
        if stress is not None and base not in VOWEL_PHONES:
            raise ValueError(f"stress digit on non-vowel ARPABET phone: {phone!r}")
        parsed.append((base, stress))

    vowel_indices = [index for index, (base, _) in enumerate(parsed) if base in VOWEL_PHONES]
    stress_at: dict[int, str] = {}
    for vowel_index in vowel_indices:
        stress = parsed[vowel_index][1]
        if stress not in {"1", "2"}:
            continue
        preceding_vowels = [index for index in vowel_indices if index < vowel_index]
        segment_start = preceding_vowels[-1] + 1 if preceding_vowels else 0
        consonants = "".join(base for base, _ in parsed[segment_start:vowel_index])
        onset_length = max((length for length in range(1, len(consonants) + 1)
                            if consonants[-length:] in ONSET_CLUSTERS), default=0)
        marker_index = vowel_index - onset_length if onset_length else vowel_index
        stress_at[marker_index] = "ˈ" if stress == "1" else "ˌ"

    output: list[str] = []
    for index, (base, stress) in enumerate(parsed):
        if index in stress_at:
            output.append(stress_at[index])
        ipa = ARPABET_TO_IPA[base]
        if base == "AH" and stress == "0":
            ipa = "ə"
        elif base == "ER" and stress == "0":
            ipa = "ɚ"
        output.append(ipa)
    return "".join(output)


def load_cmudict(path: str | Path) -> dict[str, list[str]]:
    """Read CMUdict variants and convert each ARPABET pronunciation to IPA."""
    entries: dict[str, dict[str, None]] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        body = line.partition("#")[0].strip()
        if not body:
            continue
        fields = body.split()
        if len(fields) < 2:
            continue
        word = re.sub(r"\(\d+\)$", "", fields[0])
        folded = fold_token(word)
        if folded:
            entries.setdefault(folded, {})[arpabet_to_ipa(fields[1:])] = None
    return {word: list(variants) for word, variants in entries.items()}


def merge_pronunciations(
    wikipron_variants: Iterable[str], cmudict_variants: Iterable[str]
) -> tuple[str, list[str], list[str]]:
    """Merge IPA variants, retaining the source for each distinct variant."""
    sources: dict[str, set[str]] = {}
    for source_name, variants in (("wikipron", wikipron_variants), ("cmudict", cmudict_variants)):
        for variant in variants:
            sources.setdefault(variant, set()).add(source_name)
    variants = list(sources)
    source_tags = ["both" if len(sources[variant]) == 2 else next(iter(sources[variant]))
                   for variant in variants]
    overall = "both" if all(len(value) == 2 for value in sources.values()) and sources else (
        "wikipron" if sources and all(value == {"wikipron"} for value in sources.values()) else
        "cmudict" if sources and all(value == {"cmudict"} for value in sources.values()) else
        "both" if sources else "none"
    )
    return overall, variants, source_tags
