"""Collect Wikimedia Commons word audio with nearby WikiPron negative labels."""

from __future__ import annotations

import hashlib
import json
import random
import re
import time
from collections import defaultdict
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

from sfbench.items.pronunciations import fold_token, load_cmudict, merge_pronunciations
from sfbench.phoneme.folding import normalize_ipa
from sfbench.git_guard import ensure_clean_git_tree

ROOT = Path(__file__).resolve().parents[1]
WIKIPRON_DIR = ROOT / "data/external/wikipron"
CMUDICT_PATH = ROOT / "data/external/cmudict/cmudict.dict"
MANIFEST_PATH = ROOT / "data/validation_audio/manifest.jsonl"
AUDIO_DIR = ROOT / "data/validation_audio/audio"
CANDIDATE_CACHE = ROOT / "data/validation_audio/appendix_candidate_pool.json"
SEED = 20261209
USER_AGENT = "spoken-form-bench/0.1 (phoneme validation research; kartikmunjal@users.noreply.github.com)"
ENGLISH_TSVS = ("eng_latn_us_broad.tsv", "eng_latn_uk_broad.tsv")
AUDIO_FILE_RE = re.compile(r"^File:en-(us|uk)-.+\.(?:ogg|oga|wav|mp3|flac)$", re.I)


def api_json(host: str, params: dict) -> dict:
    url = f"https://{host}/w/api.php?{urlencode(params)}"
    request = Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(6):
        try:
            with urlopen(request, timeout=60) as response:
                result = json.load(response)
            time.sleep(0.15)
            return result
        except (OSError, URLError):
            if attempt == 5:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable Wikimedia API retry loop")


def load_english_wikipron() -> dict[str, list[str]]:
    entries: dict[str, dict[str, None]] = defaultdict(dict)
    for filename in ENGLISH_TSVS:
        with (WIKIPRON_DIR / filename).open(encoding="utf-8") as stream:
            for line in stream:
                word, separator, ipa = line.rstrip("\r\n").partition("\t")
                key = fold_token(word) if separator else ""
                if key:
                    entries[key][ipa] = None
    return {word: list(variants) for word, variants in entries.items()}


def _single_word(title: str) -> bool:
    if not title or any(char.isspace() for char in title):
        return False
    plain = title.replace("’", "'").replace("'", "").replace("-", "")
    return plain.isalpha()


def _candidate_audio(images: list[dict]) -> str | None:
    files = [image["title"] for image in images if AUDIO_FILE_RE.match(image["title"])]
    us = sorted((name for name in files if name.casefold().startswith("file:en-us-")), key=str.casefold)
    uk = sorted((name for name in files if name.casefold().startswith("file:en-uk-")), key=str.casefold)
    return (us or uk or [None])[0]


def collect_page_candidates(wiki: dict[str, list[str]], target: int = 2400) -> list[dict]:
    candidates: dict[str, dict] = {}
    params = {
        "action": "query",
        "generator": "categorymembers",
        "gcmtitle": "Category:English terms with audio pronunciation",
        "gcmtype": "page",
        "gcmlimit": "500",
        "prop": "images",
        "imlimit": "max",
        "format": "json",
        "formatversion": "2",
    }
    while len(candidates) < target:
        response = api_json("en.wiktionary.org", params)
        for page in response.get("query", {}).get("pages", []):
            word = page.get("title", "")
            key = fold_token(word)
            if not _single_word(word) or key in candidates or key not in wiki:
                continue
            file_name = _candidate_audio(page.get("images", []))
            if file_name:
                candidates[key] = {"word": word, "key": key, "file_name": file_name,
                                   "wiki_ipa_variants": wiki[key],
                                   "wiktionary_page_url": "https://en.wiktionary.org/wiki/" + quote(word.replace(" ", "_"))}
        continuation = response.get("continue")
        if not continuation:
            break
        params.update(continuation)
    return list(candidates.values())


def collect_appendix_candidates(wiki: dict[str, list[str]]) -> list[dict]:
    response = api_json("en.wiktionary.org", {
        "action": "parse", "page": "Appendix:Pronunciation list of English words",
        "prop": "wikitext", "format": "json",
    })
    wikitext = response["parse"]["wikitext"]["*"]
    candidates = []
    seen = set()
    for line in wikitext.splitlines():
        if not re.match(r"^\|\s*\d*\s*\|\|", line):
            continue
        columns = re.split(r"\s*\|\|\s*", line, maxsplit=3)
        if len(columns) != 4:
            continue
        word_match = re.search(r"\[\[([^\]|]+)", columns[1])
        if not word_match:
            continue
        word = word_match.group(1)
        key = fold_token(word)
        if key in seen or key not in wiki:
            continue
        audio_files = re.findall(r"\[\[File:([^|\]]+)", columns[2], flags=re.I)
        if not audio_files:
            continue
        file_name = "File:" + audio_files[0]
        if not AUDIO_FILE_RE.match(file_name):
            # Lingua Libre files are English recordings even when their filename
            # does not include an en-us prefix.
            if "(eng)-" not in file_name.lower() or not Path(file_name).suffix.lower() in {".ogg", ".oga", ".wav", ".mp3", ".flac"}:
                continue
        seen.add(key)
        candidates.append({
            "word": word,
            "key": key,
            "file_name": file_name,
            "wiki_ipa_variants": wiki[key],
            "wiktionary_page_url": "https://en.wiktionary.org/wiki/" + quote(word.replace(" ", "_")),
        })
    return candidates


def load_lexicon_sequences(wiki: dict[str, list[str]]) -> tuple[dict[tuple[str, ...], set[str]], set[str]]:
    sequences: dict[tuple[str, ...], set[str]] = defaultdict(set)
    alphabet: set[str] = set()
    for word, variants in wiki.items():
        for variant in variants:
            phones = tuple(normalize_ipa(variant))
            if phones:
                sequences[phones].add(word)
                alphabet.update(phones)
    return sequences, alphabet


def sequence_buckets(sequence_index: dict[tuple[str, ...], set[str]]):
    first: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    last: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    bigrams: dict[tuple[str, str], set[tuple[str, ...]]] = defaultdict(set)
    by_length: dict[int, set[tuple[str, ...]]] = defaultdict(set)
    for sequence in sequence_index:
        if not sequence:
            continue
        first[sequence[0]].add(sequence)
        last[sequence[-1]].add(sequence)
        by_length[len(sequence)].add(sequence)
        for bigram in zip(sequence, sequence[1:]):
            bigrams[bigram].add(sequence)
    return first, last, bigrams, by_length


def one_phone_neighbors(sequence: tuple[str, ...], alphabet: set[str]):
    for index in range(len(sequence)):
        yield sequence[:index] + sequence[index + 1:]
        for phone in alphabet:
            if phone != sequence[index]:
                yield sequence[:index] + (phone,) + sequence[index + 1:]
    for index in range(len(sequence) + 1):
        for phone in alphabet:
            yield sequence[:index] + (phone,) + sequence[index:]


def _distance_at_most_two(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    if abs(len(left) - len(right)) > 2:
        return 3
    previous = list(range(len(right) + 1))
    for row, left_phone in enumerate(left, start=1):
        current = [row]
        for column, right_phone in enumerate(right, start=1):
            current.append(min(current[-1] + 1, previous[column] + 1,
                               previous[column - 1] + (left_phone != right_phone)))
        if min(current) > 2:
            return 3
        previous = current
    return previous[-1] if previous[-1] <= 2 else 3


def find_negative_word(
    word_key: str,
    variants: list[str],
    sequence_index: dict[tuple[str, ...], set[str]],
    alphabet: set[str],
    buckets,
    *,
    allow_two_phone_edits: bool = True,
):
    choices: set[str] = set()
    for variant in variants:
        sequence = tuple(normalize_ipa(variant))
        for neighbor in one_phone_neighbors(sequence, alphabet):
            choices.update(sequence_index.get(neighbor, set()))
    choices.discard(word_key)
    if not choices:
        pass
    else:
        return sorted(choices)[0], 1

    if not allow_two_phone_edits:
        return None
    first_index, last_index, bigram_index, by_length = buckets
    for variant in variants:
        sequence = tuple(normalize_ipa(variant))
        sequence_candidates = set(first_index.get(sequence[0], set())) if sequence else set()
        if sequence:
            sequence_candidates.update(last_index.get(sequence[-1], set()))
        for bigram in zip(sequence, sequence[1:]):
            sequence_candidates.update(bigram_index.get(bigram, set()))
        sequence_candidates = {other for other in sequence_candidates if abs(len(sequence) - len(other)) <= 2}
        if not sequence_candidates:
            for length in range(max(1, len(sequence) - 2), len(sequence) + 3):
                sequence_candidates.update(by_length.get(length, set()))
        for candidate_sequence in sequence_candidates:
            if _distance_at_most_two(sequence, candidate_sequence) == 2:
                choices.update(sequence_index[candidate_sequence])
    two_edit_choices = choices
    two_edit_choices.discard(word_key)
    return (sorted(two_edit_choices)[0], 2) if two_edit_choices else None


def commons_metadata(file_titles: list[str]) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for start in range(0, len(file_titles), 50):
        batch = file_titles[start:start + 50]
        response = api_json("commons.wikimedia.org", {
            "action": "query", "titles": "|".join(batch), "prop": "imageinfo",
            "iiprop": "url|extmetadata|user|size|mime", "format": "json", "formatversion": "2",
        })
        for page in response.get("query", {}).get("pages", []):
            info = next(iter(page.get("imageinfo", [])), None)
            if not info:
                continue
            ext = info.get("extmetadata", {})
            license_name = ext.get("LicenseShortName", {}).get("value", "").strip()
            license_url = ext.get("LicenseUrl", {}).get("value", "").strip()
            if not license_name or license_name.casefold() in {"unknown", "no license"}:
                continue
            title = page["title"]
            result[title.casefold().replace("_", " ")] = {
                "uploader": info.get("user", ""),
                "uploader_url": "https://commons.wikimedia.org/wiki/User:" + quote(info.get("user", "").replace(" ", "_")),
                "license": license_name,
                "license_url": license_url,
                "file_url": info["url"],
                "commons_page_url": info["descriptionurl"],
                "duration_seconds": info.get("duration"),
                "mime_type": info.get("mime", ""),
            }
    return result


def download_file(url: str, path: Path) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(6):
        try:
            with urlopen(request, timeout=90) as response:
                data = response.read()
            if not data:
                raise OSError("empty audio response")
            path.write_bytes(data)
            return data
        except (OSError, URLError):
            if attempt == 5:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable audio download retry loop")


def build_manifest() -> list[dict]:
    if MANIFEST_PATH.exists():
        raise FileExistsError(f"{MANIFEST_PATH} already exists; remove it manually to rebuild the audio set")
    wiki = load_english_wikipron()
    cmu = load_cmudict(CMUDICT_PATH)
    if CANDIDATE_CACHE.is_file():
        candidates = json.loads(CANDIDATE_CACHE.read_text(encoding="utf-8"))
    else:
        candidates = collect_appendix_candidates(wiki)
        CANDIDATE_CACHE.parent.mkdir(parents=True, exist_ok=True)
        CANDIDATE_CACHE.write_text(json.dumps(candidates, ensure_ascii=False), encoding="utf-8")
    print(f"Candidate words with WikiPron IPA and Wiktionary audio: {len(candidates)}")
    sequence_index, alphabet = load_lexicon_sequences(wiki)
    print(f"WikiPron phone sequences indexed: {len(sequence_index)}")
    buckets = sequence_buckets(sequence_index)
    eligible = []
    for candidate in candidates:
        partner = find_negative_word(candidate["key"], candidate["wiki_ipa_variants"], sequence_index, alphabet, buckets)
        if partner:
            candidate["negative_word"], candidate["negative_phone_distance"] = partner
            candidate["negative_wiki_ipa_variants"] = wiki[candidate["negative_word"]]
            eligible.append(candidate)
    if len(eligible) < 400:
        raise ValueError(f"only {len(eligible)} audio words have one- or two-phone WikiPron negatives; need 400")
    print(f"Candidate words with close negatives: {len(eligible)}")

    rng = random.Random(SEED)
    rng.shuffle(eligible)
    candidates_for_metadata = eligible[:min(len(eligible), 900)]
    metadata = commons_metadata([row["file_name"] for row in candidates_for_metadata])
    available = [row for row in candidates_for_metadata
                 if row["file_name"].casefold().replace("_", " ") in metadata]
    if len(available) < 400:
        raise ValueError(f"only {len(available)} candidates have Commons uploader/license metadata; need 400")
    rng.shuffle(available)
    selected = available[:400]
    split_order = list(range(400))
    random.Random(SEED).shuffle(split_order)
    calibration_indices = set(split_order[:200])

    rows = []
    for index, candidate in enumerate(selected):
        info = metadata[candidate["file_name"].casefold().replace("_", " ")]
        key = candidate["key"]
        negative = candidate["negative_word"]
        positive_cmu = cmu.get(key, [])
        negative_cmu = cmu.get(negative, [])
        positive_source, positive_variants, positive_variant_sources = merge_pronunciations(
            candidate["wiki_ipa_variants"], positive_cmu)
        _, negative_variants, negative_variant_sources = merge_pronunciations(
            candidate["negative_wiki_ipa_variants"], negative_cmu)
        file_safe = re.sub(r"[^A-Za-z0-9._-]+", "_", candidate["file_name"].split(":", 1)[-1])
        local_rel = f"data/validation_audio/audio/{index + 1:04d}_{file_safe}"
        audio_path = ROOT / local_rel
        audio_data = download_file(info["file_url"], audio_path)
        rows.append({
            "word": candidate["word"],
            "folded_word": key,
            "split": "calibration" if index in calibration_indices else "heldout",
            "file_name": candidate["file_name"],
            "audio_path": local_rel,
            "audio_sha256": hashlib.sha256(audio_data).hexdigest(),
            **info,
            "wiktionary_page_url": candidate["wiktionary_page_url"],
            "positive_ipa_variants": positive_variants,
            "positive_variant_sources": positive_variant_sources,
            "positive_source_group": "both" if positive_source == "both" else "wikipron only",
            "negative_word": negative,
            "negative_ipa_variants": negative_variants,
            "negative_variant_sources": negative_variant_sources,
            "negative_phone_distance": candidate["negative_phone_distance"],
        })
    rows.sort(key=lambda row: (row["split"], row["word"].casefold()))
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                             encoding="utf-8")
    print(f"Wrote {len(rows)} audio words to {MANIFEST_PATH.relative_to(ROOT)}")
    print(f"Calibration words: {sum(row['split'] == 'calibration' for row in rows)}")
    print(f"Held-out words: {sum(row['split'] == 'heldout' for row in rows)}")
    print(f"Words with both sources: {sum(row['positive_source_group'] == 'both' for row in rows)}")
    print(f"Words with WikiPron only: {sum(row['positive_source_group'] == 'wikipron only' for row in rows)}")
    return rows


if __name__ == "__main__":
    ensure_clean_git_tree(root=ROOT)
    build_manifest()
