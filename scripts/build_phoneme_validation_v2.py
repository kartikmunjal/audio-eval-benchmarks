"""Build fresh, Whisper-screened phoneme validation data for PREREG Amendment 4."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import re
import sys
from datetime import datetime, timezone
from collections import defaultdict
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sfbench.items.pronunciations import fold_token, load_cmudict, lookup_many_tsv
from sfbench.systems.local import WhisperSmallRecognizer
from sfbench.git_guard import ensure_clean_git_tree

OUT = ROOT / "data/validation_audio_v2"
MANIFEST = OUT / "manifest.jsonl"
SEED = 20261211
WIKI = ROOT / "data/external/wikipron"
CMU = ROOT / "data/external/cmudict/cmudict.dict"


def _old_builder():
    spec = importlib.util.spec_from_file_location("phoneme_v1_builder", ROOT / "scripts/build_phoneme_validation.py")
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def _plain_html(value: str) -> str:
    return re.sub(r"<[^>]+>", "", unescape(value)).strip()


def _metadata(titles: list[str]) -> dict[str, dict]:
    """Fetch Commons licenses and attribution plus language/accent description metadata."""
    from urllib.parse import quote
    builder = _old_builder()
    result = {}
    for start in range(0, len(titles), 50):
        response = builder.api_json("commons.wikimedia.org", {
            "action": "query", "titles": "|".join(titles[start:start + 50]),
            "prop": "imageinfo", "iiprop": "url|extmetadata|user|mime",
            "format": "json", "formatversion": "2",
        })
        for page in response.get("query", {}).get("pages", []):
            info = next(iter(page.get("imageinfo", [])), None)
            if not info:
                continue
            ext = info.get("extmetadata", {})
            get = lambda key: _plain_html(ext.get(key, {}).get("value", ""))
            license_name, license_url = get("LicenseShortName"), get("LicenseUrl")
            if not license_name or license_name.casefold() in {"unknown", "no license"}:
                continue
            artist = get("Artist")
            speaker = re.sub(r"^(?:User|Special:Contributions):\s*", "", artist, flags=re.I).strip()
            description = get("ImageDescription")
            result[page["title"].casefold().replace("_", " ")] = {
                "uploader": info.get("user", ""),
                "uploader_url": "https://commons.wikimedia.org/wiki/User:" + quote(info.get("user", "").replace(" ", "_")),
                "speaker": speaker,
                "speaker_metadata": "Commons Artist field",
                "language": "English" if re.search(r"\bEnglish\b", description, re.I) else "",
                "language_metadata": description,
                "accent": ("US" if re.search(r"\b(?:US|American) English\b", description, re.I) else
                           "UK" if re.search(r"\b(?:UK|British) English\b", description, re.I) else ""),
                "license": license_name, "license_url": license_url,
                "file_url": info["url"], "commons_page_url": info["descriptionurl"],
                "mime_type": info.get("mime", ""),
            }
    return result


def _is_word(word: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", word))


def _norm_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.casefold())


def build() -> list[dict]:
    if MANIFEST.exists():
        raise FileExistsError(f"{MANIFEST} already exists; v2 data is frozen once built")
    builder = _old_builder()
    old = [json.loads(line) for line in (ROOT / "data/validation_audio/manifest.jsonl").read_text().splitlines() if line]
    old_words = {row["folded_word"] for row in old}
    old_files = {row["file_name"].casefold() for row in old}
    # v1 has no performer field. Commons uploader IDs are the only conservative
    # available proxy; both identity fields are excluded from the fresh pool.
    old_speakers = {row["uploader"].casefold() for row in old if row.get("uploader")}
    candidates = json.loads((ROOT / "data/validation_audio/candidate_pool.json").read_text())
    candidates += json.loads((ROOT / "data/validation_audio/appendix_candidate_pool.json").read_text())
    unique = {row["file_name"].casefold(): row for row in candidates}
    candidates = list(unique.values())
    cmu = load_cmudict(CMU)
    us_path, uk_path = WIKI / "eng_latn_us_broad.tsv", WIKI / "eng_latn_uk_broad.tsv"
    keys = [row["key"] for row in candidates]
    us = lookup_many_tsv(keys, us_path)
    uk = lookup_many_tsv(keys, uk_path)
    wiki_all = builder.load_english_wikipron()
    source_index, alphabet = builder.load_lexicon_sequences(wiki_all)
    buckets = builder.sequence_buckets(source_index)
    filtered = []
    screen_counts = defaultdict(lambda: {"kept": 0, "excluded": 0})
    for candidate in candidates:
        key, word = candidate["key"], candidate["word"]
        overlap = key in old_words or candidate["file_name"].casefold() in old_files
        screen_counts["v1 word and recording disjointness"]["excluded"] += int(overlap)
        screen_counts["v1 word and recording disjointness"]["kept"] += int(not overlap)
        if overlap:
            continue
        flags = {
            "initialisms": len(word) > 1 and word.isalpha() and word.isupper(),
            "abbreviations": "." in word or bool(re.search(r"\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr)\.?$", word, re.I)),
            "all-caps tokens": len(word) > 1 and word.isalpha() and word.isupper(),
            "tokens with digits": bool(re.search(r"\d", word)),
            "single letters": len(word) == 1 and word.isalpha(),
        }
        for screen, excluded in flags.items():
            screen_counts[screen]["excluded"] += int(excluded)
            screen_counts[screen]["kept"] += int(not excluded)
        if not _is_word(word) or any(flags.values()):
            continue
        positive = list(dict.fromkeys(us.get(key, []) + uk.get(key, []) + cmu.get(key, [])))
        if not positive:
            continue
        negative = builder.find_negative_word(key, list(dict.fromkeys(us.get(key, []) + uk.get(key, []))),
                                                source_index, alphabet, buckets)
        if negative:
            candidate = dict(candidate, positive_ipa_variants=positive,
                              positive_wikipron_variants=list(dict.fromkeys(us.get(key, []) + uk.get(key, []))),
                              positive_wikipron_us_variants=list(dict.fromkeys(us.get(key, []))),
                              positive_wikipron_uk_variants=list(dict.fromkeys(uk.get(key, []))),
                              positive_cmudict_variants=cmu.get(key, []),
                              negative_word=negative[0], negative_phone_distance=negative[1],
                              negative_ipa_variants=wiki_all.get(negative[0], []) + cmu.get(negative[0], []))
            filtered.append(candidate)
    metadata = _metadata([row["file_name"] for row in filtered])
    eligible = []
    whisper = WhisperSmallRecognizer()
    for row in filtered:
        info = metadata.get(row["file_name"].casefold().replace("_", " "))
        checks = [
            ("Commons license and source URL metadata", bool(info and info["license"] and info["file_url"])),
            ("English language in Commons file description", bool(info and info["language"] == "English")),
            ("US/UK accent in Commons file description", bool(info and info["accent"])),
            ("speaker present and disjoint from v1 uploader proxy", bool(info and info["speaker"] and info["speaker"].casefold() not in old_speakers)),
        ]
        failed = False
        for screen, passed in checks:
            screen_counts[screen]["kept"] += int(passed)
            screen_counts[screen]["excluded"] += int(not passed)
            if not passed:
                failed = True
                break
        if failed:
            continue
        audio_name = re.sub(r"[^A-Za-z0-9._-]+", "_", row["file_name"].split(":", 1)[-1])
        path = OUT / "audio" / audio_name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = path.read_bytes() if path.is_file() else builder.download_file(info["file_url"], path)
        transcript = whisper.transcribe(path, max_new_tokens=24, num_beams=1)
        screen_counts["frozen Whisper transcript matches normalized label"]["kept"] += int(_norm_text(transcript) == _norm_text(row["word"]))
        screen_counts["frozen Whisper transcript matches normalized label"]["excluded"] += int(_norm_text(transcript) != _norm_text(row["word"]))
        if _norm_text(transcript) != _norm_text(row["word"]):
            path.unlink(missing_ok=True)
            continue
        neg_variants = list(dict.fromkeys(row["negative_ipa_variants"]))
        if not neg_variants:
            path.unlink(missing_ok=True)
            continue
        source, positive_variants, positive_sources = builder.merge_pronunciations(
            row["positive_wikipron_variants"], row["positive_cmudict_variants"])
        negative_source, negative_variants, negative_sources = builder.merge_pronunciations(
            wiki_all.get(row["negative_word"], []), cmu.get(row["negative_word"], []))
        group = "both" if source == "both" else (
            "wikipron only" if row["positive_wikipron_variants"] else "cmudict only")
        candidate_row = {
            "word": row["word"], "folded_word": row["key"], "file_name": row["file_name"],
            "audio_path": str(path.relative_to(ROOT)), "audio_sha256": hashlib.sha256(data).hexdigest(),
            **info, "source_url": row["wiktionary_page_url"], "wiktionary_page_url": row["wiktionary_page_url"],
            "whisper_transcript": transcript,
            "positive_ipa_variants": positive_variants,
            "positive_variant_sources": positive_sources,
            "positive_wikipron_us_variants": row["positive_wikipron_us_variants"],
            "positive_wikipron_uk_variants": row["positive_wikipron_uk_variants"],
            "positive_source_group": group, "negative_word": row["negative_word"],
            "negative_ipa_variants": negative_variants or neg_variants,
            "negative_variant_sources": negative_sources or ["wikipron"] * len(neg_variants),
            "negative_phone_distance": row["negative_phone_distance"],
        }
        eligible.append(candidate_row)
    if len({row["speaker"] for row in eligible}) < 2:
        raise ValueError("fewer than two independent speakers survived all non-PER validity screens")
    speakers = sorted({row["speaker"] for row in eligible})
    random.Random(SEED).shuffle(speakers)
    calibration_speakers = set(speakers[:len(speakers) // 2])
    for row in eligible:
        row["split"] = "calibration" if row["speaker"] in calibration_speakers else "heldout"
    if not any(row["split"] == "calibration" for row in eligible) or not any(row["split"] == "heldout" for row in eligible):
        raise ValueError("speaker split did not produce both calibration and held-out examples")
    OUT.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in sorted(eligible, key=lambda x: (x["split"], x["word"].casefold()))), encoding="utf-8")
    report_path = ROOT / "results/validation/phoneme_v2_screens.txt"
    fingerprint = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
    whisper_version = whisper.version + ";decode:greedy;max_new_tokens:24"
    git_commit = __import__("subprocess").run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                               check=True, capture_output=True, text=True).stdout.strip()
    lines = ["V2 non-PER validity screens", f"Validation-set fingerprint: {fingerprint}",
             f"Git commit: {git_commit}",
             f"Systems: {WhisperSmallRecognizer.name} ({whisper_version}); Commons file-metadata API",
             f"Seed: {SEED}", f"Timestamp: {datetime.now(timezone.utc).isoformat()}", "",
             f"Candidate records after label/negative construction: {len(filtered)}"]
    for name, counts in screen_counts.items():
        lines.append(f"{name}: kept {counts['kept']}; excluded {counts['excluded']}")
    lines += [f"Final screen-kept records: {len(eligible)}", f"Distinct speaker metadata IDs: {len(speakers)}",
              "Speaker caveat: v1 lacks speaker metadata; v1 Commons uploader IDs were conservatively used as the exclusion proxy.",
              "Scope limit: the frozen Whisper-small exact-word screen removes difficult recordings."]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return eligible


if __name__ == "__main__":
    ensure_clean_git_tree(root=ROOT)
    build()
