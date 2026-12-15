"""Generate a scorer v2 case set (PREREG Amendment 12.4) from wikitext-103-raw-v1.

Usage (development set):  scorer_v2_cases.py --seed 20261216 --prefix dev --n-pos 80 --n-neg 80 --out ...
Usage (gate set):         scorer_v2_cases.py --seed 20261217 --prefix gate --n-pos 30 --n-neg 30 --exclude <dev cases> ...

Labels come from construction (see sfbench.normalize.v2_cases). Sentences are excluded when their normalized text
hash matches any item under data/heldout/ (the only heldout read before the gate) or any sentence in --exclude.
A sidecar <out>.meta.json records the commit, seeds, source revision and hashes, package versions and timestamp.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.natural_labels import sentence_texts, word_count
from sfbench.normalize.v2_cases import (
    CATEGORIES, NEGATIVE_KINDS, POSITIVE_KINDS, Candidate, build_case, candidates_from_sentence, detokenize_wikitext,
    norm_hash,
)
from sfbench.phase1 import git_dirty, package_version, source_commit

HELDOUT_FILES = ("test.jsonl", "natural.jsonl", "natural_final.jsonl")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def heldout_hashes() -> tuple[set[str], dict[str, str]]:
    """Normalized hashes of every `written` sentence under data/heldout/. Nothing else is read from those files."""
    hashes, files = set(), {}
    for name in HELDOUT_FILES:
        path = ROOT / "data" / "heldout" / name
        files[name] = sha256_file(path)
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                hashes.add(norm_hash(json.loads(line)["written"]))
    return hashes, files


def quotas(total: int, kinds: tuple[str, ...]) -> list[tuple[str, int]]:
    base, extra = divmod(total, len(kinds))
    return [(kind, base + (1 if index < extra else 0)) for index, kind in enumerate(kinds)]


def collect_pool(source: Path, cap: int, banned: set[str]) -> tuple[dict[str, dict[str, Candidate]], dict[str, int]]:
    import pyarrow.parquet as pq

    pools: dict[str, dict[str, Candidate]] = {c: {} for c in CATEGORIES}
    stats = {"rows": 0, "sentences": 0, "excluded_heldout_or_dev": 0}
    reader = pq.ParquetFile(source)
    for batch in reader.iter_batches(batch_size=2000, columns=["text"]):
        for text in batch.column("text").to_pylist():
            stats["rows"] += 1
            if not text.strip() or text.lstrip().startswith("="):
                continue
            for sentence in sentence_texts(detokenize_wikitext(text)):
                if not 7 <= word_count(sentence) <= 40 or "@" in sentence or "<" in sentence:
                    continue
                if any(ord(ch) > 127 and ch not in "€£₹¥" for ch in sentence):
                    continue
                stats["sentences"] += 1
                key = norm_hash(sentence)
                if key in banned:
                    stats["excluded_heldout_or_dev"] += 1
                    continue
                for cand in candidates_from_sentence(sentence):
                    if len(pools[cand.category]) < cap:
                        pools[cand.category].setdefault(key, cand)
        if all(len(p) >= cap for p in pools.values()):
            break
    return pools, stats


def select(pool: dict[str, Candidate], n_pos: int, n_neg: int, rng: random.Random, prefix: str, category: str) -> list[dict]:
    ordered = sorted(pool.values(), key=lambda c: c.key)
    rng.shuffle(ordered)
    used: set[str] = set()
    cases: list[dict] = []
    plan = quotas(n_pos, POSITIVE_KINDS) + quotas(n_neg, NEGATIVE_KINDS)
    for kind, count in plan:
        made = 0
        for cand in ordered:
            if made == count:
                break
            if cand.key in used:
                continue
            partner = None
            if kind == "swapped":
                partner = next((p for p in rng.sample(ordered, k=min(25, len(ordered)))
                                if p.key != cand.key and p.value != cand.value), None)
            case = build_case(kind, cand, partner, rng)
            if case is None or case["transcript"] == "" and kind != "deleted":
                continue
            used.add(cand.key)
            case["source_sentence_sha256"] = cand.key
            cases.append(case)
            made += 1
        if made < count:
            raise SystemExit(f"{category}: only {made} of {count} cases possible for kind {kind}")
    for index, case in enumerate(cases):
        case["case_id"] = f"{prefix}-{category}-{index:04d}"
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--n-pos", type=int, required=True)
    parser.add_argument("--n-neg", type=int, required=True)
    parser.add_argument("--source", required=True, help="wikitext-103-raw-v1 parquet shard")
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--exclude", default=None, help="earlier case set whose sentences are excluded")
    parser.add_argument("--pool-cap", type=int, default=3000)
    parser.add_argument("--allow-dirty", action="store_true", help="local iteration only; official runs refuse a dirty tree")
    args = parser.parse_args()
    if not args.allow_dirty:
        ensure_clean_git_tree(root=ROOT)
    commit, dirty = source_commit(ROOT), git_dirty(ROOT)

    banned, heldout_files = heldout_hashes()
    heldout_count = len(banned)
    exclude_info = None
    if args.exclude:
        rows = [json.loads(line) for line in Path(args.exclude).read_text(encoding="utf-8").splitlines() if line.strip()]
        banned |= {norm_hash(r["written"]) for r in rows}
        exclude_info = {"file": args.exclude, "sha256": sha256_file(Path(args.exclude)), "sentences": len(rows)}
    source = Path(args.source)
    pools, stats = collect_pool(source, args.pool_cap, banned)
    rng = random.Random(args.seed)
    cases: list[dict] = []
    for category in CATEGORIES:
        cases.extend(select(pools[category], args.n_pos, args.n_neg, rng, args.prefix, category))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as stream:
        for case in cases:
            stream.write(json.dumps(case, ensure_ascii=False, sort_keys=True) + "\n")
    meta = {
        "cases_file": out.name, "cases_sha256": sha256_file(out), "cases": len(cases), "seed": args.seed,
        "per_category": {c: {"positive": sum(1 for x in cases if x["category"] == c and x["label"] == "pass"),
                             "negative": sum(1 for x in cases if x["category"] == c and x["label"] == "fail")}
                         for c in CATEGORIES},
        "source": {"dataset": "Salesforce/wikitext wikitext-103-raw-v1", "file": source.name,
                   "revision": args.source_revision, "sha256": sha256_file(source)},
        "pool": {"cap_per_category": args.pool_cap, "sizes": {c: len(pools[c]) for c in CATEGORIES}, **stats},
        "heldout_exclusion": {"files": heldout_files, "item_hashes": heldout_count,
                              "sentences_excluded_while_scanning": stats["excluded_heldout_or_dev"]},
        "dev_exclusion": exclude_info,
        "git_commit": commit, "git_dirty_at_start": dirty,
        "versions": {"num2words": package_version("num2words"), "pyarrow": package_version("pyarrow")},
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "systems": "no recognizer or TTS system is involved; labels are by construction",
    }
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8",
                                             newline="\n")
    print(json.dumps(meta, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
