"""Score a scorer v2 case set with sfbench scorer 2.0.0 and apply the Amendment 12.4 gate rule.

Gate rule (Amendment 12.4): pooled agreement >= 98%, every category >= 95%, at most one false pass per category,
60 cases per category (30 positive, 30 negative), categories numbers, dates_times, currency, phone_id_acronym.
One attempt. The same code evaluates the development set (--mode dev, informational, no verdict wording).
"""

from __future__ import annotations

import argparse
import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import Item
from sfbench.normalize.scorer_v2 import SCORER_NAME, SCORER_VERSION, score_v2_detail
from sfbench.phase1 import git_dirty, package_version, source_commit

CATEGORIES = ("numbers", "dates_times", "currency", "phone_id_acronym")
POOLED_MIN, CATEGORY_MIN, MAX_FALSE_PASSES, CASES_PER_CATEGORY = 0.98, 0.95, 1, 60


def load_cases(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def to_item(case: dict) -> Item:
    return Item(id=case["case_id"], category=case["category"], written=case["written"],
                target_span=case["target_span"], value=case["value"], accepted_spoken=case["accepted_spoken"])


def evaluate(cases: list[dict]) -> list[dict]:
    rows = []
    for case in cases:
        detail = score_v2_detail(case["transcript"], to_item(case))
        rows.append({**case, "verdict": detail.verdict, "agree": detail.verdict == (case["label"] == "pass"),
                     "window": detail.window, "widened": detail.widened, "reason": detail.reason,
                     "parsed": detail.parsed})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--mode", choices=("dev", "gate"), required=True)
    parser.add_argument("--allow-dirty", action="store_true", help="local iteration only")
    args = parser.parse_args()
    if not args.allow_dirty:
        ensure_clean_git_tree(root=ROOT)
    start_commit, start_dirty = source_commit(ROOT), git_dirty(ROOT)
    cases_path = Path(args.cases)
    meta_path = cases_path.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    cases = load_cases(cases_path)
    rows = evaluate(cases)

    out: list[str] = []
    w = out.append
    gate = args.mode == "gate"
    w(f"Scorer v2 {'gate (Amendment 12.4)' if gate else 'development-set evaluation (informational, not the gate)'}")
    w(f"Scorer: {SCORER_NAME} {SCORER_VERSION}; v1 is unchanged and remains the primary scorer")
    w(f"Cases file: {cases_path.as_posix()} sha256 {hashlib.sha256(cases_path.read_bytes()).hexdigest()}; "
      f"cases {len(cases)}")
    if meta:
        w(f"Case-set seed: {meta.get('seed')}; source {meta['source']['dataset']} revision {meta['source']['revision']} "
          f"file {meta['source']['file']} sha256 {meta['source']['sha256']}")
        w(f"Case-set git commit: {meta.get('git_commit')}; generated {meta.get('timestamp')}")
        w(f"Held-out exclusion: {meta['heldout_exclusion']['item_hashes']} held-out item hashes; "
          f"{meta['heldout_exclusion']['sentences_excluded_while_scanning']} candidate sentences excluded while scanning")
        if meta.get("dev_exclusion"):
            w(f"Disjoint from the development set: {meta['dev_exclusion']['file']} sha256 {meta['dev_exclusion']['sha256']} "
              f"({meta['dev_exclusion']['sentences']} sentences)")
    w(f"Git commit (this run): {start_commit}; git dirty at start: {'yes' if start_dirty else 'no'}")
    w(f"Versions: num2words {package_version('num2words')}; numpy {package_version('numpy')}")
    w("Systems: no recognizer or TTS system is involved; case labels come from construction")
    w(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    w("")
    w("category | positives | negatives | cases | agreement | false passes | false fails | category criteria")
    pooled_ok = pooled_total = 0
    category_status: dict[str, bool] = {}
    for category in CATEGORIES:
        sub = [r for r in rows if r["category"] == category]
        pos = sum(1 for r in sub if r["label"] == "pass")
        neg = len(sub) - pos
        ok = sum(1 for r in sub if r["agree"])
        false_pass = sum(1 for r in sub if r["label"] == "fail" and r["verdict"])
        false_fail = sum(1 for r in sub if r["label"] == "pass" and not r["verdict"])
        rate = ok / len(sub) if sub else 0.0
        sized = len(sub) == CASES_PER_CATEGORY and pos == neg == CASES_PER_CATEGORY // 2
        passed = rate >= CATEGORY_MIN and false_pass <= MAX_FALSE_PASSES and (sized or not gate)
        category_status[category] = passed
        pooled_ok += ok
        pooled_total += len(sub)
        w(f"{category} | {pos} | {neg} | {len(sub)} | {100 * rate:.2f}% ({ok}/{len(sub)}) | {false_pass} | "
          f"{false_fail} | {'MEETS' if passed else 'FAILS'} (>= {100 * CATEGORY_MIN:.0f}%, <= {MAX_FALSE_PASSES} false pass"
          f"{'' if sized or not gate else '; WRONG CASE COUNT'})")
    pooled = pooled_ok / pooled_total if pooled_total else 0.0
    w(f"pooled | | | {pooled_total} | {100 * pooled:.2f}% ({pooled_ok}/{pooled_total}) | "
      f"{sum(1 for r in rows if r['label'] == 'fail' and r['verdict'])} | "
      f"{sum(1 for r in rows if r['label'] == 'pass' and not r['verdict'])} | "
      f"{'MEETS' if pooled >= POOLED_MIN else 'FAILS'} (>= {100 * POOLED_MIN:.0f}%)")
    w("")
    if gate:
        overall = pooled >= POOLED_MIN and all(category_status.values())
        w(f"Overall gate under Amendment 12.4: {'PASS' if overall else 'FAIL'}")
        for category in CATEGORIES:
            if overall:
                w(f"  {category}: valid under v2")
            elif not category_status[category]:
                w(f"  {category}: INVALID under v2 (failed its own criteria)")
            else:
                w(f"  {category}: met its own criteria, but the overall gate failed on the pooled criterion; treated as "
                  "INVALID under v2 (conservative reading, flagged for the owner)")
        w("A failed gate is a finding: v2 is not changed after this run (Amendment 12.4).")
        w("")
    w("agreement by kind (category | kind | label | cases | agree)")
    tally = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        key = (r["category"], r["kind"], r["label"])
        tally[key][0] += 1
        tally[key][1] += r["agree"]
    for (category, kind, label), (n, agree) in sorted(tally.items()):
        w(f"{category} | {kind} | {label} | {n} | {agree}")
    w("")
    w("disagreements (case id | kind | label | v2 verdict | reason | window | parsed)")
    for r in rows:
        if not r["agree"]:
            w(f"{r['case_id']} | {r['kind']} | {r['label']} | {'pass' if r['verdict'] else 'fail'} | {r['reason']} | "
              f"{r['window']} | {r['parsed']}")
    text = "\n".join(out) + "\n"
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
