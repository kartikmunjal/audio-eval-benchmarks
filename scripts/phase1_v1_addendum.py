"""Write results/phase1/v1_validity_addendum.txt (Amendment 12.1). Counts are read from the Amendment 11 audit files.

The existing v1 reports are not edited; this addendum sits beside them.
"""

from __future__ import annotations

import collections
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.phase1 import git_dirty, source_commit

ADJ = ROOT / "data" / "handchecks" / "natural_audit_adjudication.jsonl"
AUDIT = ROOT / "results" / "phase1" / "natural_failure_audit.csv"
OUT = ROOT / "results" / "phase1" / "v1_validity_addendum.txt"
NATURAL_FINGERPRINT = "4794fec601a5680d1f79f3e2757d9d037a47bc4fbfa3568df94e8294156b2fee"


def main() -> int:
    ensure_clean_git_tree(root=ROOT)
    import hashlib

    adj = [json.loads(line) for line in ADJ.read_text(encoding="utf-8").splitlines() if line.strip()]
    sampled = list(csv.DictReader(AUDIT.open(encoding="utf-8")))
    cat_of = {row["item_id"]: row["category"] for row in sampled}
    counts: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for row in adj:
        counts[cat_of.get(row["item_id"], "unknown")][row["label"]] += 1
    lines = [
        "Addendum to the v1 phase 1 reports (PREREG Amendment 12.1). The existing reports are not edited.",
        f"Git commit: {source_commit(ROOT)}; git dirty at start: {'yes' if git_dirty(ROOT) else 'no'}",
        f"Item-set fingerprints: natural {NATURAL_FINGERPRINT}; test as in results/phase1/test_report.txt",
        "Systems: sfbench scorer 1.x (v1) verdicts as printed in the reports; no system was run for this addendum.",
        "Seeds: audit sampling seed 20261215 (results/phase1/natural_failure_audit.csv); primary synthesis seed 20261213",
        f"Audit sources: {ADJ.relative_to(ROOT).as_posix()} sha256 {hashlib.sha256(ADJ.read_bytes()).hexdigest()}; "
        f"{AUDIT.relative_to(ROOT).as_posix()} sha256 {hashlib.sha256(AUDIT.read_bytes()).hexdigest()}",
        "Adjudicator of the audit rows: Claude (not blind, not human), per the adjudication file.",
        f"Timestamp: {datetime.now(timezone.utc).isoformat()}",
        f"Audited rows: {len(adj)} adjudicated, {len(sampled)} sampled in the audit CSV.",
        "",
        "Counts from the adjudication file, by category:",
    ]
    for category in ("numbers", "dates_times"):
        c = counts[category]
        total = sum(c.values())
        lines.append(f"  natural {category}: {total} rows; scorer_error {c['scorer_error']}; "
                     f"real_failure {c['real_failure']}; ambiguous {c['ambiguous']}")
    unknown = counts.get("unknown")
    if unknown:
        lines.append(f"  rows whose item is not in the audit CSV: {sum(unknown.values())}")
    lines += [
        "",
        "Validity under v1 (Amendment 12.1 and 10.1):",
        "  INVALID as scored by v1 (Amendment 12.1): natural numbers, natural dates_times, natural currency, and the "
        "natural H1 verdict.",
        "  INVALID (Amendment 10.1, unchanged): phone_id_acronym on both splits.",
        "  Stands as printed: the test split v1 verdict, and the v1 reports themselves.",
        "  Scorer v2 (Amendment 12.2) is a secondary analysis; v1 remains the primary scorer of this study.",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
