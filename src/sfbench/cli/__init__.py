"""Command-line interface for sfbench."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import textwrap

from sfbench.items.operations import print_reviewed_counts, print_selfcheck, validate_reviewed_items
from sfbench.items.schema import Item, read_jsonl
from sfbench.items.operations import freeze_reviewed_items
from sfbench.items.overlap import check_natural_against_controlled, check_training_overlaps
from sfbench.normalize.cases import validate_cases
from sfbench.git_guard import ensure_clean_git_tree

DEFAULT_ITEMS_PATH = Path("data/items/candidates_reviewed.jsonl")
DEFAULT_CASES_PATH = Path("data/handchecks/normalizer_cases.jsonl")
DEFAULT_DEV_PATH = Path("data/items/dev.jsonl")
DEFAULT_TEST_PATH = Path("data/heldout/test.jsonl")
DEFAULT_FINGERPRINT_PATH = Path("data/items/FINGERPRINT")
SPLIT_PATHS = {
    "dev": DEFAULT_DEV_PATH,
    "test": DEFAULT_TEST_PATH,
    "natural": Path("data/heldout/natural_final.jsonl"),
}


def _format_table(headers: list[str], rows: list[list[str]]) -> str:
    all_rows = [headers, *rows]
    widths = [min(48, max(len(row[index]) for row in all_rows)) for index in range(len(headers))]

    def wrap_row(row: list[str]) -> list[list[str]]:
        return [textwrap.wrap(value, width=widths[index], break_long_words=True, break_on_hyphens=False) or [""]
                for index, value in enumerate(row)]

    def border() -> str:
        return "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    output = [border()]
    for row_index, row in enumerate(all_rows):
        wrapped = wrap_row(row)
        for line in range(max(map(len, wrapped))):
            output.append("| " + " | ".join((cell[line] if line < len(cell) else "").ljust(widths[index])
                                                 for index, cell in enumerate(wrapped)) + " |")
        if row_index == 0:
            output.append(border())
    return "\n".join(output)


def _items_stats(path: Path) -> None:
    items = read_jsonl(path)
    counts = Counter((item.category, item.source) for item in items)
    categories = sorted(Item.CATEGORIES)
    rows = [[category, str(counts[(category, "rule")]), str(counts[(category, "drafted")]),
             str(counts[(category, "rule")] + counts[(category, "drafted")])]
            for category in categories]
    totals = ["TOTAL", str(sum(counts[(category, "rule")] for category in categories)),
              str(sum(counts[(category, "drafted")] for category in categories)), str(len(items))]
    print(_format_table(["category", "rule", "drafted", "total"], [*rows, totals]))


def _items_review(path: Path, category: str) -> None:
    items = [item for item in read_jsonl(path) if item.category == category and not item.reviewed]
    if not items:
        print(f"No unreviewed items in category {category}.")
        return
    rows = [[item.id, item.target_span, item.value, item.written, "; ".join(item.accepted_spoken)] for item in items]
    print(_format_table(["id", "target_span", "value", "written", "accepted_spoken"], rows))
    print(f"{len(items)} unreviewed item(s) in category {category}.")


def _read_transcripts(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            if not isinstance(row, dict) or set(row) != {"item_id", "transcript"}:
                raise ValueError(f"{path}:{line_number}: expected exactly item_id and transcript fields")
            if not isinstance(row["item_id"], str) or not row["item_id"].strip():
                raise ValueError(f"{path}:{line_number}: item_id must be a non-empty string")
            if not isinstance(row["transcript"], str):
                raise ValueError(f"{path}:{line_number}: transcript must be a string")
            rows.append(row)
    return rows


def _score_transcripts(args: argparse.Namespace) -> None:
    item_path = args.items or SPLIT_PATHS[args.split]
    items = read_jsonl(item_path)
    item_by_id = {item.id: item for item in items}
    if len(item_by_id) != len(items):
        raise ValueError(f"{item_path}: duplicate item ids")
    rows = _read_transcripts(args.transcripts)
    transcript_by_id = {}
    for row in rows:
        if row["item_id"] in transcript_by_id:
            raise ValueError(f"{args.transcripts}: duplicate item_id {row['item_id']}")
        transcript_by_id[row["item_id"]] = row["transcript"]
    missing = sorted(set(item_by_id) - set(transcript_by_id))
    extra = sorted(set(transcript_by_id) - set(item_by_id))
    if missing or extra:
        raise ValueError(f"transcript coverage mismatch; missing={missing[:10]}, extra={extra[:10]}")

    if args.scorer == "v1":
        from sfbench.normalize.parser import score_transcript as scorer
        scorer_version = "1.0.0 (Amendment 9)"
    else:
        from sfbench.normalize.scorer_v2 import SCORER_VERSION, score_v2 as scorer
        scorer_version = SCORER_VERSION

    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True,
                                text=True).stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        commit = "unavailable"
    items_sha256 = hashlib.sha256(item_path.read_bytes()).hexdigest()
    canonical_fingerprint = items_sha256
    if args.items is None and args.split in {"dev", "test"} and DEFAULT_FINGERPRINT_PATH.is_file():
        canonical_fingerprint = DEFAULT_FINGERPRINT_PATH.read_text(encoding="utf-8").strip()
    metadata = {
        "_meta": True,
        "item_set_fingerprint": canonical_fingerprint,
        "items_sha256": items_sha256,
        "items": item_path.as_posix(),
        "git_commit": commit,
        "system": {"name": args.system_name, "version": args.system_version},
        "scorer": {"name": args.scorer, "version": scorer_version},
        "split": args.split,
        "seed": args.seed,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    scored = []
    for item in items:
        transcript = transcript_by_id[item.id]
        scored.append({"item_id": item.id, "category": item.category, "transcript": transcript,
                       "pass": bool(scorer(transcript, item))})

    destination = sys.stdout if args.output == Path("-") else args.output.open("w", encoding="utf-8", newline="\n")
    try:
        print(json.dumps(metadata, ensure_ascii=False, separators=(",", ":")), file=destination)
        for row in scored:
            print(json.dumps(row, ensure_ascii=False, separators=(",", ":")), file=destination)
    finally:
        if destination is not sys.stdout:
            destination.close()
    passed = sum(row["pass"] for row in scored)
    print(f"scored {len(scored)} items with {args.scorer}: {passed} pass, {len(scored) - passed} fail",
          file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sfbench", description="Spoken-form benchmark tools")
    top = parser.add_subparsers(dest="command", required=True)
    items = top.add_parser("items", help="inspect benchmark items")
    item_commands = items.add_subparsers(dest="items_command", required=True)

    item_commands.add_parser("stats", help="count reviewed items by category and source")

    review = item_commands.add_parser("review", help="print unreviewed items for a category")
    review.add_argument("--category", required=True, choices=sorted(Item.CATEGORIES))

    item_commands.add_parser("validate", help="validate the human-reviewed item file")

    item_commands.add_parser("selfcheck", help="check accepted forms against the normalizer")

    item_commands.add_parser("freeze", help="freeze reviewed items into stratified dev and test splits")
    overlap = item_commands.add_parser("check-overlap", help="check training JSONL against all frozen benchmark splits")
    overlap.add_argument("train_file", type=Path)
    item_commands.add_parser("check-natural-overlap", help="check natural items against the controlled dev/test set")

    normalizer = top.add_parser("normalizer", help="normalizer evaluation tools")
    normalizer_commands = normalizer.add_subparsers(dest="normalizer_command", required=True)
    normalizer_validate = normalizer_commands.add_parser("validate", help="score checked, non-excluded verified cases")
    normalizer_validate.add_argument("--cases", type=Path, default=DEFAULT_CASES_PATH)
    normalizer_validate.add_argument("--categories", nargs="+", choices=sorted(Item.CATEGORIES),
                                     help="limit the agreement report to selected categories")
    normalizer_validate.add_argument("--minimum-per-category", type=int, default=20,
                                     help="minimum usable cases required per reported category (default: 20)")

    smoke = top.add_parser("smoke", help="run ten local Piper to Whisper smoke items from dev")
    smoke.add_argument("--voice", default="default")
    smoke.add_argument("--allow-dirty", action="store_true", help="allow a dirty-tree smoke; it is not an official result")

    phoneme = top.add_parser("phoneme", help="calibrate and validate phoneme error scoring")
    phoneme_commands = phoneme.add_subparsers(dest="phoneme_command", required=True)
    phoneme_commands.add_parser("calibrate", help="score calibration audio and freeze tau")
    phoneme_commands.add_parser("validate", help="score held-out validation audio at frozen tau")

    score = top.add_parser("score", help="score a complete JSONL transcript set against a committed split")
    score.add_argument("transcripts", type=Path, help="JSONL with exactly item_id and transcript fields")
    score.add_argument("--split", required=True, choices=sorted(SPLIT_PATHS))
    score.add_argument("--scorer", required=True, choices=("v1", "v2"))
    score.add_argument("--system-name", required=True)
    score.add_argument("--system-version", required=True)
    score.add_argument("--seed", default="not-applicable")
    score.add_argument("--items", type=Path, help="override the committed path for the selected split")
    score.add_argument("--output", type=Path, default=Path("-"), help="output JSONL path (default: stdout)")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "items" and args.items_command == "stats":
        _items_stats(DEFAULT_ITEMS_PATH)
    elif args.command == "items" and args.items_command == "freeze":
        try:
            freeze_reviewed_items(DEFAULT_ITEMS_PATH, DEFAULT_DEV_PATH, DEFAULT_TEST_PATH, DEFAULT_FINGERPRINT_PATH)
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))
    elif args.command == "items" and args.items_command == "check-overlap":
        try:
            if check_training_overlaps(args.train_file):
                raise SystemExit(1)
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))
    elif args.command == "items" and args.items_command == "check-natural-overlap":
        try:
            if check_natural_against_controlled():
                raise SystemExit(1)
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))
    elif args.command == "items" and args.items_command == "review":
        _items_review(DEFAULT_ITEMS_PATH, args.category)
    elif args.command == "items" and args.items_command == "validate":
        try:
            items = validate_reviewed_items(DEFAULT_ITEMS_PATH)
            print_reviewed_counts(items)
            print(f"PASS: {DEFAULT_ITEMS_PATH} is valid ({len(items)} total item(s)).")
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))
    elif args.command == "items" and args.items_command == "selfcheck":
        try:
            items = validate_reviewed_items(DEFAULT_ITEMS_PATH)
            print_selfcheck(items)
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))
    elif args.command == "normalizer" and args.normalizer_command == "validate":
        try:
            items = validate_reviewed_items(DEFAULT_ITEMS_PATH)
            passed = validate_cases(args.cases, items,
                                    set(args.categories) if args.categories else None,
                                    minimum_per_category=args.minimum_per_category)
            if not passed:
                raise SystemExit(1)
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))
    elif args.command == "smoke":
        from sfbench.systems.smoke import run_smoke

        ensure_clean_git_tree(allow_dirty=args.allow_dirty, smoke=True)
        rows = run_smoke(DEFAULT_DEV_PATH, voice=args.voice)
        print("smoke test, not a result")
        print(_format_table(["item_id", "category", "tts", "tts_version", "recognizer", "asr_version", "transcript", "score"],
                            [[row["item_id"], row["category"], row["tts_name"], row["tts_version"],
                              row["asr_name"], row["asr_version"], row["transcript"], row["score"]]
                             for row in rows]))
        if any(row["score"].startswith("BLOCKED:") for row in rows):
            raise SystemExit(1)
    elif args.command == "phoneme" and args.phoneme_command == "calibrate":
        from sfbench.phoneme.scoring import calibrate as calibrate_phoneme

        ensure_clean_git_tree()
        try:
            calibrate_phoneme()
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
    elif args.command == "phoneme" and args.phoneme_command == "validate":
        from sfbench.phoneme.scoring import validate as validate_phoneme

        ensure_clean_git_tree()
        try:
            passed = validate_phoneme()
            if not passed:
                raise SystemExit(1)
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
    elif args.command == "score":
        try:
            _score_transcripts(args)
        except (FileNotFoundError, ValueError) as exc:
            parser.error(str(exc))


if __name__ == "__main__":
    main()
