"""Build token-level IPA records from the pinned local WikiPron TSVs."""

from __future__ import annotations

import json
from pathlib import Path

from sfbench.items.pronunciations import (
    english_sources,
    fold_token,
    item_tokens,
    load_cmudict,
    lookup_many_tsv,
    merge_pronunciations,
    source_language_sources,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data/external/wikipron"
ITEMS_PATH = ROOT / "data/items/candidates_reviewed.jsonl"
OUTPUT_PATH = ROOT / "data/items/pronunciations.jsonl"
REPORT_PATH = ROOT / "docs/PRONUNCIATION_COVERAGE.md"
CMUDICT_PATH = ROOT / "data/external/cmudict/cmudict.dict"


def build() -> tuple[list[dict], str]:
    items = [json.loads(line) for line in ITEMS_PATH.read_text(encoding="utf-8").splitlines() if line]
    items = [item for item in items if item["category"] in {"names", "domain_terms"}]
    tokens = list(dict.fromkeys(token for item in items for token in item_tokens(item["target_span"])))
    english_paths = english_sources(SOURCE_DIR)
    english = {path: lookup_many_tsv(tokens, path) for path in english_paths}
    source_paths = source_language_sources(SOURCE_DIR)
    source = {path: lookup_many_tsv(tokens, path) for path in source_paths}
    cmudict = load_cmudict(CMUDICT_PATH)

    records: list[dict] = []
    category_order = ("names", "domain_terms")
    source_order = ("wikipron only", "cmudict only", "both", "none")
    item_counts = {category: {source_name: 0 for source_name in source_order} for category in category_order}
    token_counts = {category: {source_name: 0 for source_name in source_order} for category in category_order}
    uncovered: dict[str, list[str]] = {category: [] for category in category_order}
    item_totals = {category: 0 for category in category_order}
    token_totals = {category: 0 for category in category_order}
    for item in items:
        item_id = item["id"]
        category = item["category"]
        item_totals[category] += 1
        pending: list[dict] = []
        unique_tokens = list(dict.fromkeys(item_tokens(item["target_span"])))
        for token in unique_tokens:
            key = fold_token(token)
            english_hits = [path for path in english_paths if english[path].get(key)]
            if english_hits:
                wiki_variants = list(dict.fromkeys(ipa for path in english_hits for ipa in english[path][key]))
                wiki_paths = english_hits
                wiki_section = ["english"]
            else:
                wiki_paths = [path for path in source_paths if source[path].get(key)]
                wiki_variants = list(dict.fromkeys(ipa for path in wiki_paths for ipa in source[path][key]))
                wiki_section = list(dict.fromkeys(path.name.split("_", 1)[0] for path in wiki_paths))
            cmu_variants = cmudict.get(key, [])
            token_source, variants, variant_sources = merge_pronunciations(wiki_variants, cmu_variants)
            category_token_source = {
                "wikipron": "wikipron only",
                "cmudict": "cmudict only",
                "both": "both",
                "none": "none",
            }[token_source]
            token_counts[category][category_token_source] += 1
            token_totals[category] += 1
            pending.append({
                "token": token,
                "source": token_source,
                "ipa_variants": variants,
                "variant_sources": variant_sources,
                "wiki_paths": wiki_paths,
                "section": wiki_section,
                "wiki_covered": bool(wiki_variants),
                "cmu_covered": bool(cmu_variants),
            })

        wiki_complete = all(row["wiki_covered"] for row in pending)
        cmu_complete = all(row["cmu_covered"] for row in pending)
        union_complete = all(row["source"] != "none" for row in pending)
        if not union_complete:
            item_source = "none"
            uncovered[category].append(item_id)
        elif wiki_complete and cmu_complete:
            item_source = "both"
        elif wiki_complete:
            item_source = "wikipron only"
        elif cmu_complete:
            item_source = "cmudict only"
        else:
            # Each source contributes to a fully covered item, but neither alone
            # covers every token.
            item_source = "both"
        item_counts[category][item_source] += 1
        tier = "verified" if union_complete else "unverified"
        for row in pending:
            source_files = [f"wikipron:{path.name}" for path in row["wiki_paths"]]
            if row["cmu_covered"]:
                source_files.append("cmudict:cmudict.dict")
            records.append({
                "item_id": item_id,
                "token": row["token"],
                "source": row["source"],
                "ipa_variants": row["ipa_variants"],
                "variant_sources": row["variant_sources"],
                "source_tsv": ";".join(source_files) if source_files else None,
                "section": ";".join(row["section"] + (["english"] if row["cmu_covered"] and "english" not in row["section"] else [])) or None,
                "tier": tier,
            })

    lines = ["# Pronunciation coverage", "",
             "Coverage merges WikiPron IPA with CMUdict converted from ARPABET. Item categories measure which source is sufficient for full coverage: `wikipron only` means WikiPron covers every token but CMUdict alone does not; `cmudict only` is the converse; `both` means both sources individually cover the whole item, or the item requires their combination; `none` means at least one token has no entry in either source. A source may still contribute alternate IPA variants to an item classified as covered by the other source. Token counts classify each token by its exact available source(s).", "",
             "## Item-level coverage", "",
             "| Category | WikiPron only | CMUdict only | Both | None | Covered | Total |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for category in category_order:
        counts = item_counts[category]
        covered = item_totals[category] - counts["none"]
        lines.append(f"| {category} | {counts['wikipron only']} | {counts['cmudict only']} | {counts['both']} | {counts['none']} | {covered} | {item_totals[category]} |")
    lines.extend(["", "## Token-level coverage", "",
                  "| Category | WikiPron only | CMUdict only | Both | None | Total tokens |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"])
    for category in category_order:
        counts = token_counts[category]
        lines.append(f"| {category} | {counts['wikipron only']} | {counts['cmudict only']} | {counts['both']} | {counts['none']} | {token_totals[category]} |")
    lines.extend(["", "## Uncovered item IDs", ""])
    for category in category_order:
        lines.append(f"### {category}")
        lines.append("")
        lines.append(", ".join(uncovered[category]) if uncovered[category] else "None")
        lines.append("")
    return records, "\n".join(lines)


def main() -> None:
    records, report = build()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
                           encoding="utf-8")
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
