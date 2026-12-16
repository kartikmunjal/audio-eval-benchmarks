"""Create the reviewed Phase 1b dev failure audit without changing row order."""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/phase1b/dev_failure_audit.csv"
OUTPUT = ROOT / "results/phase1b/dev_failure_audit_labeled.csv"
ADJUDICATOR = "Claude (not blind, not human)"

LABELS = {
    **{n: "scorer_false_fail" for n in (2, 6, 31)},
    **{n: "ambiguous" for n in (1, 19)},
    **{n: "v2_correct_v1_false_fail" for n in (4, 5, 16, 17, 18, 23, 35, 36)},
}
EXPECTED = Counter({
    "scorer_false_fail": 3,
    "ambiguous": 2,
    "v2_correct_v1_false_fail": 8,
    "real_failure": 27,
})


def main() -> None:
    with SOURCE.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 40:
        raise ValueError(f"expected 40 data rows, found {len(rows)}")
    for number, row in enumerate(rows, 1):
        row["label"] = LABELS.get(number, "real_failure")
        row["adjudicator"] = ADJUDICATOR
        # scorer_v2 deliberately has no parsed value for carrier-rule categories,
        # and can fail before parsing for other categories. Record those states
        # explicitly instead of serializing Python None or an empty CSV field.
        if not row["v2_parsed_value"]:
            row["v2_parsed_value"] = (
                "not_applicable (v1 carrier rule)"
                if row["category"] in {"names", "domain_terms"}
                else "no_value_parsed"
            )
    counts = Counter(row["label"] for row in rows)
    assert counts == EXPECTED, (counts, EXPECTED)
    fields = list(rows[0])
    with OUTPUT.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("rows=40; " + "; ".join(f"{key}={counts[key]}" for key in EXPECTED))


if __name__ == "__main__":
    main()
