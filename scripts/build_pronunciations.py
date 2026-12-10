"""Build token-level IPA records from the pinned local WikiPron TSVs."""

from __future__ import annotations

import json
from pathlib import Path

from sfbench.items.pronunciations import (
    english_sources,
    fold_token,
    item_tokens,
    lookup_many_tsv,
    source_language_sources,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data/external/wikipron"
ITEMS_PATH = ROOT / "data/items/candidates_reviewed.jsonl"
OUTPUT_PATH = ROOT / "data/items/pronunciations.jsonl"
REPORT_PATH = ROOT / "docs/PRONUNCIATION_COVERAGE.md"


def build() -> tuple[list[dict], dict[str, list[str]]]:
    items = [json.loads(line) for line in ITEMS_PATH.read_text(encoding="utf-8").splitlines() if line]
    items = [item for item in items if item["category"] in {"names", "domain_terms"}]
    tokens = list(dict.fromkeys(token for item in items for token in item_tokens(item["target_span"])))
    english_paths = english_sources(SOURCE_DIR)
    english = {path: lookup_many_tsv(tokens, path) for path in english_paths}
    source_paths = source_language_sources(SOURCE_DIR)
    source = {path: lookup_many_tsv(tokens, path) for path in source_paths}

    records: list[dict] = []
    item_coverage: dict[str, bool] = {}
    missing_by_item: dict[str, list[str]] = {}
    for item in items:
        item_id = item["id"]
        item_missing: list[str] = []
        pending: list[tuple[str, list[str], list[Path], str]] = []
        unique_tokens = list(dict.fromkeys(item_tokens(item["target_span"])))
        for token in unique_tokens:
            key = fold_token(token)
            english_hits = [path for path in english_paths if english[path].get(key)]
            if english_hits:
                variants = list(dict.fromkeys(ipa for path in english_hits for ipa in english[path][key]))
                pending.append((token, variants, english_hits, "english"))
                continue
            source_hits = [path for path in source_paths if source[path].get(key)]
            if source_hits:
                for path in source_hits:
                    code = path.name.split("_", 1)[0]
                    pending.append((token, source[path][key], [path], code))
            else:
                item_missing.append(token)
                pending.append((token, [], [], ""))
        item_coverage[item_id] = not item_missing
        if item_missing:
            missing_by_item[item_id] = item_missing
        tier = "verified" if not item_missing else "unverified"
        for token, variants, paths, section in pending:
            records.append({
                "item_id": item_id,
                "token": token,
                "ipa_variants": variants,
                "source_tsv": ";".join(path.name for path in paths) if paths else None,
                "section": section or None,
                "tier": tier,
            })
    return records, {category: [item["id"] for item in items
                               if item["category"] == category and not item_coverage[item["id"]]]
                     for category in ("names", "domain_terms")}


def main() -> None:
    records, unverified = build()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
                           encoding="utf-8")
    counts = {category: sum(1 for line in ITEMS_PATH.read_text(encoding="utf-8").splitlines()
                            if line and json.loads(line)["category"] == category)
              for category in ("names", "domain_terms")}
    lines = ["# WikiPron pronunciation coverage", "",
             "Coverage is item-level: every word in `target_span` needs an English-section or available source-language IPA entry. English US and UK entries are combined when present. If English is absent, all matching available source-language TSV entries are retained as separate records. Items with any missing token are marked `unverified` on every token record; the missing token itself has an empty IPA list and null source.", "",
             "| Category | Fully covered | Unverified |", "| --- | ---: | ---: |"]
    for category in ("names", "domain_terms"):
        missing = unverified[category]
        lines.append(f"| {category} | {counts[category] - len(missing)} | {len(missing)} |")
    lines.extend(["", "## Unverified item IDs", ""])
    for category in ("names", "domain_terms"):
        lines.append(f"### {category}")
        lines.append("")
        lines.append(", ".join(unverified[category]) if unverified[category] else "None")
        lines.append("")
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
