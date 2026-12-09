"""Command-line interface for sfbench."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import textwrap

from sfbench.items.schema import Item, read_jsonl

DEFAULT_ITEMS_PATH = Path("data/items/candidates.jsonl")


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

    stats = item_commands.add_parser("stats", help="count items by category and source")
    stats.add_argument("--path", type=Path, default=DEFAULT_ITEMS_PATH, help="JSONL file (default: data/items/candidates.jsonl)")

    review = item_commands.add_parser("review", help="print unreviewed items for a category")
    review.add_argument("--category", required=True, choices=sorted(Item.CATEGORIES))
    review.add_argument("--path", type=Path, default=DEFAULT_ITEMS_PATH, help="JSONL file (default: data/items/candidates.jsonl)")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "items" and args.items_command == "stats":
        _items_stats(args.path)
    elif args.command == "items" and args.items_command == "review":
        _items_review(args.path, args.category)


if __name__ == "__main__":
    main()
