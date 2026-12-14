"""Command-line interface for sfbench."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import textwrap

from sfbench.items.operations import print_reviewed_counts, print_selfcheck, validate_reviewed_items
from sfbench.items.schema import Item, read_jsonl
from sfbench.items.operations import freeze_reviewed_items
from sfbench.items.overlap import check_natural_against_controlled, check_training_overlaps
from sfbench.normalize.cases import validate_cases
from sfbench.git_guard import ensure_clean_git_tree
from sfbench.systems.smoke import run_smoke
from sfbench.phoneme.scoring import calibrate as calibrate_phoneme, validate as validate_phoneme

DEFAULT_ITEMS_PATH = Path("data/items/candidates_reviewed.jsonl")
DEFAULT_CASES_PATH = Path("data/handchecks/normalizer_cases.jsonl")
DEFAULT_DEV_PATH = Path("data/items/dev.jsonl")
DEFAULT_TEST_PATH = Path("data/heldout/test.jsonl")
DEFAULT_FINGERPRINT_PATH = Path("data/items/FINGERPRINT")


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
        ensure_clean_git_tree()
        try:
            calibrate_phoneme()
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
    elif args.command == "phoneme" and args.phoneme_command == "validate":
        ensure_clean_git_tree()
        try:
            passed = validate_phoneme()
            if not passed:
                raise SystemExit(1)
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))


if __name__ == "__main__":
    main()
