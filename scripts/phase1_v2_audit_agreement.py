"""Run frozen scorer v2 once on the 30 audited natural rows and compare with the Amendment 11 adjudication.

Writes results/phase1/v2_audit_agreement.txt. Secondary, Amendment 12. v2 was frozen (tag scorer-v2.0.0) before this run
and is not changed by it. The adjudication is by Claude, not blind, not human. Ambiguous rows are reported separately.
Reading rule: scorer_error means the transcript carries the target value, so a correct scorer passes; real_failure means a
correct scorer fails.
"""

from __future__ import annotations

import collections
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import read_jsonl
from sfbench.normalize import scorer_v2
from sfbench.normalize.parser import score_transcript
from sfbench.phase1 import git_dirty, source_commit

ADJ = ROOT / "data" / "handchecks" / "natural_audit_adjudication.jsonl"
AUDIT = ROOT / "results" / "phase1" / "natural_failure_audit.csv"
ITEMS = ROOT / "data" / "heldout" / "natural_final.jsonl"
OUT = ROOT / "results" / "phase1" / "v2_audit_agreement.txt"
TAG = "secondary, Amendment 12"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ensure_clean_git_tree(root=ROOT)
    adj = [json.loads(line) for line in ADJ.read_text(encoding="utf-8").splitlines() if line.strip()]
    audit = {(r["item_id"], r["tts"], r["recognizer"]): r for r in csv.DictReader(AUDIT.open(encoding="utf-8"))}
    items = {i.id: i for i in read_jsonl(ITEMS)}
    tag_commit = subprocess.run(["git", "rev-list", "-n", "1", "scorer-v2.0.0"], cwd=ROOT, capture_output=True,
                                text=True).stdout.strip()
    rows = []
    for a in adj:
        key = (a["item_id"], a["tts"], a["recognizer"])
        transcript = audit[key]["transcript"]
        item = items[a["item_id"]]
        detail = scorer_v2.score_v2_detail(transcript, item)
        rows.append({**a, "category": item.category, "v1": bool(score_transcript(transcript, item)),
                     "v2": detail.verdict, "reason": detail.reason, "window": detail.window, "parsed": detail.parsed})
    lines = [
        f"Scorer v2 on the 30 audited natural rows ({TAG}). One run of the frozen scorer; v2 is not changed by it.",
        f"Scorer v2: version {scorer_v2.SCORER_VERSION}, git tag scorer-v2.0.0 = {tag_commit}",
        f"Git commit (this run): {source_commit(ROOT)}; git dirty at start: {'yes' if git_dirty(ROOT) else 'no'}",
        f"Inputs: {ADJ.relative_to(ROOT).as_posix()} sha256 {sha(ADJ)}; {AUDIT.relative_to(ROOT).as_posix()} sha256 "
        f"{sha(AUDIT)}; {ITEMS.relative_to(ROOT).as_posix()} sha256 {sha(ITEMS)}",
        "Adjudicator of the labels: Claude (not blind, not human). Audit sampling seed 20261215.",
        "Systems: stored transcripts only (piper and qwen3-tts audio, whisper-small, B100 adapters, moonshine-base); "
        "no system was run. No seed is used by this script.",
        f"Timestamp: {datetime.now(timezone.utc).isoformat()}",
        "Command: python -X utf8 scripts/phase1_v2_audit_agreement.py",
        "Reading: scorer_error = the transcript carries the target, so agreement means v2 PASS; real_failure = agreement "
        "means v2 FAIL. These rows are all v1 failures that were sampled; this is not a random sample of all rows.",
        "",
        f"## Agreement with the adjudication, ambiguous rows excluded ({TAG})",
    ]
    clear = [r for r in rows if r["label"] in ("scorer_error", "real_failure")]
    agree = [r for r in clear if (r["label"] == "scorer_error") == r["v2"]]
    lines.append(f"  clear rows {len(clear)}; v2 agrees with the adjudication on {len(agree)}")
    for label in ("scorer_error", "real_failure"):
        sub = [r for r in clear if r["label"] == label]
        lines.append(f"  {label}: {len(sub)} rows; v2 PASS {sum(r['v2'] for r in sub)}; v2 FAIL {sum(not r['v2'] for r in sub)}")
    lines.append("  by category (clear rows): " + "; ".join(
        f"{c} {sum(1 for r in agree if r['category'] == c)}/{sum(1 for r in clear if r['category'] == c)}"
        for c in ("numbers", "dates_times")))
    lines += ["", f"## Ambiguous rows, reported separately and not counted above ({TAG})"]
    amb = [r for r in rows if r["label"] == "ambiguous"]
    lines.append(f"  ambiguous rows {len(amb)}; v2 PASS {sum(r['v2'] for r in amb)}; v2 FAIL {sum(not r['v2'] for r in amb)}")
    lines += ["", "## Rows (item | tts | recognizer | category | adjudication | v1 | v2 | v2 reason | window | parsed | note)"]
    for r in rows:
        lines.append(" | ".join([r["item_id"], r["tts"], r["recognizer"], r["category"], r["label"],
                                 "pass" if r["v1"] else "fail", "pass" if r["v2"] else "fail", r["reason"],
                                 str(r["window"]), str(r["parsed"]), r["note"]]))
    lines += ["", "## Disagreements (clear rows where v2 differs from the adjudication)"]
    for r in clear:
        if (r["label"] == "scorer_error") != r["v2"]:
            lines.append(f"  {r['item_id']} {r['tts']} {r['recognizer']}: adjudicated {r['label']}, v2 "
                         f"{'PASS' if r['v2'] else 'FAIL'} ({r['reason']}; window {r['window']})")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
