"""Final natural-split rater evaluation: prepare blind packet, rate, then score."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sfbench.items.natural_labels import parse_natural_target

DATA = ROOT / "data/heldout/natural.jsonl"
CACHE = ROOT / "data/external/wikipedia-natural-candidates-g100-s20261209.json"
HANDCHECKS = ROOT / "data/handchecks"
PACKET = HANDCHECKS / "natural_rater_packet.jsonl"
PARSER = HANDCHECKS / "natural_rater_parser.jsonl"
QWEN = HANDCHECKS / "natural_rater_qwen.jsonl"
CLAUDE = HANDCHECKS / "natural_rater_claude.jsonl"
PROMPT = HANDCHECKS / "natural_qwen_rater_prompt.txt"
ADJUDICATION = HANDCHECKS / "natural_adjudication.jsonl"
CATEGORIES = ("numbers", "dates_times", "currency", "phone_id_acronym", "names", "domain_terms")
SEED = 20261209
MODEL_REPO = "Qwen/Qwen2.5-7B-Instruct-GGUF"
MODEL_REVISION = "bb5d59e06d9551d752d08b292a50eb208b07ab1f"
MODEL_PATTERNS = ["qwen2.5-7b-instruct-q4_k_m-*.gguf"]


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()


def metadata(path: Path, system: str, version: str, seed: int = SEED) -> dict:
    return {"_meta": True, "item_set_fingerprint": fingerprint(DATA), "git_commit": commit(),
            "systems": [{"name": system, "version": version}], "seed": seed,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "result_file": str(path.relative_to(ROOT))}


def prepare() -> None:
    # This is the final-evaluation entry point and the only code in this script
    # that opens the held-out natural split.
    rows = read_jsonl(DATA)
    packet, parser_rows = [], []
    for row in rows:
        packet.append({"item_id": row["id"], "sentence": row["written"], "span": row["target_span"]})
        category = row["category"]
        if category in {"names", "domain_terms"}:
            value = row["value"]
        else:
            parsed = parse_natural_target(category, row["target_span"])
            value = parsed[0] if parsed else None
        parser_rows.append({"item_id": row["id"], "category": category, "value": value,
                            "usable": bool(value is not None)})
    HANDCHECKS.mkdir(parents=True, exist_ok=True)
    PACKET.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in packet), encoding="utf-8")
    PARSER.write_text(json.dumps(metadata(PARSER, "sfbench natural written-form parser", "project code")) + "\n" +
                      "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in parser_rows), encoding="utf-8")
    CLAUDE.touch(exist_ok=True)

    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    candidates = cache["candidates"]
    unlabeled = cache.get("unlabeled", {})
    print("Natural split selection funnel (counts from frozen builder cache and evaluation code)")
    print("Sentences scanned: unavailable; the frozen build cache did not persist this count")
    for category in CATEGORIES:
        found = len(candidates.get(category, [])) + len(unlabeled.get(category, []))
        parseable = len(candidates.get(category, []))
        unparseable = len(unlabeled.get(category, []))
        sampled = sum(row["category"] == category for row in rows)
        print(f"{category}: candidate spans found={found}; parser-labelable={parseable}; "
              f"parser-unlabelable={unparseable}; sampled into final set={sampled}")
    print(f"Total sampled: {len(rows)}")
    print("Parser success filter for inclusion: yes for numeric/currency/date/ID candidates; "
          "names and domain terms use their separate title/lexicon eligibility rules.")
    print(f"Blind packet rows: {len(packet)}")
    print(f"Parser rater rows: {len(parser_rows)}")
    print(f"Claude placeholder: {CLAUDE.relative_to(ROOT)} (empty; awaiting user-supplied ratings)")


def normalize_value(category: str, value: object) -> str | None:
    if value is None:
        return None
    value = " ".join(str(value).strip().split())
    if category == "not_a_target":
        return None
    if category == "numbers":
        value = value.replace(",", "")
        value = re.sub(r"(?i)(st|nd|rd|th)$", "", value)
        try:
            from decimal import Decimal
            return format(Decimal(value).normalize(), "f").removesuffix(".0")
        except Exception:
            return value
    if category == "dates_times":
        return value.upper()
    if category == "currency":
        match = re.fullmatch(r"([\d,]+(?:\.\d+)?)\s+([A-Za-z]{3})", value)
        if match:
            from decimal import Decimal
            return f"{format(Decimal(match.group(1).replace(',', '')).normalize(), 'f')} {match.group(2).upper()}"
        return value.upper()
    if category == "phone_id_acronym":
        return re.sub(r"[^A-Za-z0-9]", "", value).upper()
    if category in {"names", "domain_terms"}:
        return value
    return value


def run_qwen(model_dir: Path) -> None:
    try:
        from llama_cpp import Llama
    except ImportError as exc:
        raise SystemExit("Install llama-cpp-python to run the pinned local GGUF model") from exc
    packet = read_jsonl(PACKET)
    model_files = sorted(model_dir.glob("*.gguf"))
    if len(model_files) != 2:
        raise SystemExit(f"Expected two split Q4_K_M GGUF files in {model_dir}; found {len(model_files)}")
    hashes = {path.name: fingerprint(path) for path in model_files}
    model = Llama(model_path=str(model_files[0]), n_ctx=2048, n_threads=16, n_gpu_layers=0,
                  seed=SEED, verbose=False)
    prompt_template = PROMPT.read_text(encoding="utf-8")
    outputs = []
    for index, item in enumerate(packet, 1):
        prompt = prompt_template.format(sentence=item["sentence"], span=item["span"])
        response = model.create_chat_completion(
            messages=[{"role": "user", "content": prompt}], temperature=0.0,
            seed=SEED, max_tokens=140,
            response_format={"type": "json_object"})
        content = response["choices"][0]["message"]["content"]
        try:
            answer = json.loads(content)
            category = answer.get("category")
            if category not in (*CATEGORIES, "not_a_target"):
                raise ValueError("invalid category")
            value = normalize_value(category, answer.get("value"))
            usable = answer.get("usable") is True and value is not None
            if category == "not_a_target":
                value, usable = None, answer.get("usable") is True
        except (ValueError, TypeError, json.JSONDecodeError):
            category, value, usable = "not_a_target", None, False
        outputs.append({"item_id": item["item_id"], "category": category,
                        "value": value, "usable": usable})
        if index % 10 == 0 or index == len(packet):
            print(f"Qwen rated {index}/{len(packet)}", flush=True)
    version = f"repo:{MODEL_REPO};revision:{MODEL_REVISION};quantization:Q4_K_M;files:{json.dumps(hashes, sort_keys=True)}"
    QWEN.write_text(json.dumps(metadata(QWEN, MODEL_REPO, version)) + "\n" +
                    "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in outputs), encoding="utf-8")
    print(f"Qwen run finished: {len(outputs)} rows; usable={sum(row['usable'] for row in outputs)}; "
          f"unusable={sum(not row['usable'] for row in outputs)}")
    for category in (*CATEGORIES, "not_a_target"):
        print(f"Qwen category {category}: {sum(row['category'] == category for row in outputs)}")


def cohens_kappa(a: list[str], b: list[str]) -> float:
    if not a:
        return float("nan")
    labels = sorted(set(a) | set(b))
    observed = sum(x == y for x, y in zip(a, b)) / len(a)
    expected = sum((a.count(label) / len(a)) * (b.count(label) / len(b)) for label in labels)
    return (observed - expected) / (1 - expected) if expected < 1 else float("nan")


def fleiss_kappa(triples: list[list[str]]) -> float:
    if not triples:
        return float("nan")
    labels = sorted({label for row in triples for label in row})
    n, raters = len(triples), len(triples[0])
    proportions = {label: sum(row.count(label) for row in triples) / (n * raters) for label in labels}
    observed = sum((sum(count * count for count in
                        [row.count(label) for label in labels]) - raters) /
                   (raters * (raters - 1)) for row in triples) / n
    expected = sum(value * value for value in proportions.values())
    return (observed - expected) / (1 - expected) if expected < 1 else float("nan")


def bootstrap_ci(values: list[float], statistic, seed: int = SEED) -> tuple[float, float]:
    import random
    if not values:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    samples = []
    for _ in range(10_000):
        sample = [values[rng.randrange(len(values))] for _ in values]
        result = statistic(sample)
        if math.isfinite(result):
            samples.append(result)
    samples.sort()
    if not samples:
        return float("nan"), float("nan")
    return samples[int(.025 * (len(samples) - 1))], samples[int(.975 * (len(samples) - 1))]


def _print_stat(label: str, items: list[dict], statistic) -> None:
    point = statistic(items)
    lo, hi = bootstrap_ci(items, statistic)
    print(f"{label}: {point:.6f} (95% bootstrap CI {lo:.6f}, {hi:.6f}; n={len(items)})")


def score() -> None:
    files = (PARSER, QWEN, CLAUDE)
    if not all(path.is_file() and path.stat().st_size for path in files):
        raise SystemExit("Claude ratings are not in place yet; agreement statistics were not computed.")
    all_raters = [read_jsonl(path) for path in files]
    parsed = [rows[1:] if rows and rows[0].get("_meta") else rows for rows in all_raters]
    maps = [{row["item_id"]: row for row in rows} for rows in parsed]
    ids = list(maps[0])
    if any(set(mapping) != set(ids) for mapping in maps[1:]):
        raise SystemExit("Rater outputs must contain the same item ids.")
    records = []
    for item_id in ids:
        triple = [mapping[item_id] for mapping in maps]
        for row in triple:
            row["value"] = normalize_value(row["category"], row.get("value"))
        records.append({"item_id": item_id, "raters": triple})

    print("Three-rater category agreement (10,000 item bootstrap resamples; seed 20261209)")
    pairs = ((0, 1, "parser / Qwen"), (0, 2, "parser / Claude"), (1, 2, "Qwen / Claude"))
    for name, subset in [("pooled", records)] + [(category, [r for r in records
                                       if any(x["category"] == category for x in r["raters"])])
                                      for category in CATEGORIES]:
        print(f"[{name}]")
        for left, right, pair_name in pairs:
            _print_stat(f"Cohen kappa {pair_name}", subset,
                        lambda rs, l=left, r=right: cohens_kappa(
                            [x["raters"][l]["category"] for x in rs],
                            [x["raters"][r]["category"] for x in rs]))
        _print_stat("Fleiss kappa", subset,
                    lambda rs: fleiss_kappa([[x["category"] for x in r["raters"]] for r in rs]))
        for left, right, pair_name in pairs:
            eligible = [r for r in subset if r["raters"][left]["category"] == r["raters"][right]["category"]
                        and r["raters"][left]["usable"] and r["raters"][right]["usable"]]
            _print_stat(f"Exact value agreement {pair_name} among same-category usable items", eligible,
                        lambda rs, l=left, r=right: sum(
                            x["raters"][l]["value"] == x["raters"][r]["value"] for x in rs) / len(rs)
                        if rs else float("nan"))
        eligible_all = [r for r in subset if len({x["category"] for x in r["raters"]}) == 1
                        and all(x["usable"] for x in r["raters"])]
        _print_stat("Three-way exact value agreement among unanimous-category usable items", eligible_all,
                    lambda rs: sum(len({x["value"] for x in r["raters"]}) == 1 for r in rs) / len(rs)
                    if rs else float("nan"))

    accepted, adjudication = [], []
    for record in records:
        raters = record["raters"]
        unanimous = (len({r["category"] for r in raters}) == 1 and
                     len({r["value"] for r in raters}) == 1 and
                     all(r["usable"] is True for r in raters))
        (accepted if unanimous else adjudication).append(record)
    versions = []
    for path, name, rows in zip(files, ("parser", "Qwen", "Claude"), all_raters):
        if rows and rows[0].get("_meta"):
            versions.extend(rows[0].get("systems", []))
        else:
            versions.append({"name": name, "version": "user-supplied ratings"})
    adjudication_meta = metadata(ADJUDICATION, "natural three-rater adjudication", "agreement script")
    adjudication_meta["systems"] = versions
    ADJUDICATION.write_text(json.dumps(adjudication_meta) + "\n" +
                            "".join(json.dumps({"item_id": record["item_id"],
                                                "parser": record["raters"][0],
                                                "qwen": record["raters"][1],
                                                "claude": record["raters"][2]}, ensure_ascii=False) + "\n"
                                     for record in adjudication), encoding="utf-8")
    print(f"Accepted by unanimous rule: {len(accepted)}")
    print(f"Sent to author adjudication: {len(adjudication)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare", help="final evaluation command: prepare blind packet and parser baseline")
    run = sub.add_parser("run-qwen", help="rate packet with the pinned local Qwen GGUF")
    run.add_argument("--model-dir", type=Path, required=True)
    sub.add_parser("score", help="score agreement after all three rater files exist")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare()
    elif args.command == "run-qwen":
        run_qwen(args.model_dir)
    else:
        score()


if __name__ == "__main__":
    main()
