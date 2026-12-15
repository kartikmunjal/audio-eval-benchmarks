"""Amendment 13: flip breakdown, flip audit sample (unlabelled) and bare-hour H1 sensitivity for scorer v2.

Uses the tagged scorer v2 (scorer-v2.0.0, no change) and the committed stored transcripts. Writes
results/phase1/v2_flip_breakdown.txt, v2_flip_audit.csv and v2_h1_sensitivity.txt. All v2 numbers: secondary, Amendment 12/13.

Rule attribution for a flip (first match wins; a heuristic label of the v2 behaviour that differs from v1, not a proof):
  all-numeric date   dates_times item whose target_span is an all-numeric date
  hour without minutes  dates_times time item whose target_span is a bare hour with am/pm (for example "9 pm")
  12-hour time       dates_times time item whose target_span has am/pm (and minutes)
  Rs/rupees          currency item, "rs"/"rupee" in the target_span or the decode window
  scale words        currency or numbers item with a scale word (thousand/million/billion/trillion) in the window or span
  phone_id window    phone_id_acronym item
  window anchoring   numbers, dates_times or currency otherwise (v2 parses only the aligned window, v1 the whole sentence)
  other              anything else
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import collections
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.normalize import scorer_v2
from sfbench.normalize.parser import score_transcript
from sfbench.phase1 import (
    BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, FAMILIES, PRIMARY_CATEGORIES, RECOGNIZERS, attribution, family_fails,
    git_dirty, runtime_line, source_commit,
)
import phase1_v2_rescore as rs

SEED = 20261218
TTS_NAMES = rs.TTS_NAMES
CATEGORIES = rs.CATEGORIES
ALL_NUMERIC_DATE = re.compile(r"^\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}$")
BARE_HOUR = re.compile(r"(?<![\d:.])(1[0-2]|0?[1-9])\s*(a\.?\s?m\.?|p\.?\s?m\.?)(?![A-Za-z0-9])", re.I)
AMPM = re.compile(r"\b(?:a\.?\s?m|p\.?\s?m)\b", re.I)
RULES = ["all-numeric date", "12-hour time", "hour without minutes", "Rs/rupees", "window anchoring", "scale words",
         "phone_id window", "other"]
MINUTES_TOKEN = re.compile(r"^\d{1,2}[.:]\d{2}$")


def rule_of(item, detail) -> str:
    span, window = item.target_span.strip(), [t.lower() for t in detail.window]
    is_time = item.category == "dates_times" and scorer_v2._time_of(item.value) is not None
    if item.category == "dates_times" and ALL_NUMERIC_DATE.match(span):
        return "all-numeric date"
    if is_time and BARE_HOUR.fullmatch(span):
        return "hour without minutes"
    if is_time and AMPM.search(span):
        return "12-hour time"
    if item.category == "currency" and (re.search(r"\brs\b|rupee", span, re.I) or "rs" in window or "rupees" in window):
        return "Rs/rupees"
    if item.category in ("currency", "numbers") and (any(t in scorer_v2._SCALE_WORDS for t in window) or
                                                   any(s in span.lower() for s in scorer_v2._SCALE_WORDS)):
        return "scale words"
    if item.category == "phone_id_acronym":
        return "phone_id window"
    if item.category in ("numbers", "dates_times", "currency"):
        return "window anchoring"
    return "other"


def is_bare_hour_pass(item, detail) -> bool:
    """v2 passed an HH:MM item on a window with no minutes and no AM/PM."""
    if item.category != "dates_times" or scorer_v2._time_of(item.value) is None or not detail.verdict:
        return False
    window = [t.lower() for t in detail.window]
    if any(t in scorer_v2._MERIDIEM or ":" in t or MINUTES_TOKEN.match(t) for t in window):
        return False
    return sum(1 for t in window if re.fullmatch(r"\d+", t)) < 2


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    ensure_clean_git_tree(root=ROOT)
    start_commit, dirty = source_commit(ROOT), git_dirty(ROOT)
    import subprocess
    tag_commit = subprocess.run(["git", "rev-list", "-n", "1", "scorer-v2.0.0"], cwd=ROOT, capture_output=True,
                                text=True).stdout.strip()
    flips, tables, details, datas = [], {}, {}, {}
    for split, spec in rs.SPLITS.items():
        data = rs.load_split(split, spec)
        datas[split] = data
        items, clips, recs = data["items"], data["clips"], data["recs"]
        dead = {k for k, r in clips.items() if r["error"] is not None or r["babble"]}
        t1, t2, det = {}, {}, {}
        for tts in TTS_NAMES:
            for item in items:
                for rec in RECOGNIZERS:
                    key = (tts, item.id, rec)
                    row = None if (tts, item.id) in dead else recs[key]
                    if row is None or row["error"] is not None:
                        t1[key] = t2[key] = False
                        continue
                    d = scorer_v2.score_v2_detail(row["transcript"], item)
                    t1[key], t2[key], det[key] = bool(score_transcript(row["transcript"], item)), d.verdict, d
                    if t1[key] != t2[key]:
                        flips.append({"split": split, "item": item, "tts": tts, "rec": rec, "transcript": row["transcript"],
                                      "dir": "v1fail_v2pass" if t2[key] else "v1pass_v2fail", "detail": d,
                                      "rule": rule_of(item, d)})
        tables[split], details[split] = {"v1": t1, "v2": t2}, det

    # ---- 1. breakdown ----
    L = [f"v2 flip breakdown (Amendment 13; {rs.TAG}). Tagged scorer v2 (scorer-v2.0.0 = {tag_commit}), no scorer change.",
         f"Git commit: {start_commit}; git dirty at start: {'yes' if dirty else 'no'}; runtime: {runtime_line()}",
         "Inputs: committed stored transcripts and audio manifests (see v2_rescore_report.txt for sha256). No seed (counts only).",
         f"Timestamp: {datetime.now(timezone.utc).isoformat()}",
         "Command: python -X utf8 scripts/phase1_v2_flips.py",
         "A flip is a decode whose v1 and v2 verdicts differ. The rule column is the heuristic attribution defined in the "
         "script docstring (first match wins).", ""]
    for split in rs.SPLITS:
        for direction in ("v1fail_v2pass", "v1pass_v2fail"):
            sub = [f for f in flips if f["split"] == split and f["dir"] == direction]
            L.append(f"## {split}: {direction} ({len(sub)} decodes)")
            L.append("  category | " + " | ".join(RULES) + " | total")
            for cat in CATEGORIES:
                c = collections.Counter(f["rule"] for f in sub if f["item"].category == cat)
                L.append(f"  {cat} | " + " | ".join(str(c[r]) for r in RULES) + f" | {sum(c.values())}")
            c = collections.Counter(f["rule"] for f in sub)
            L.append("  all | " + " | ".join(str(c[r]) for r in RULES) + f" | {len(sub)}")
            L.append("")
    Path(ROOT / "results/phase1/v2_flip_breakdown.txt").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(L))

    # ---- 2. audit sample ----
    rng = np.random.default_rng(SEED)
    sample = []
    notes = []
    for split, n in (("natural", 30), ("test", 20)):
        pool = sorted([f for f in flips if f["split"] == split and f["dir"] == "v1fail_v2pass"],
                      key=lambda f: (f["item"].id, f["tts"], f["rec"]))
        cats = [c for c in CATEGORIES if any(f["item"].category == c for f in pool)]
        sizes = {c: sum(1 for f in pool if f["item"].category == c) for c in cats}
        quota = {c: n * sizes[c] / len(pool) for c in cats}
        alloc = {c: int(quota[c]) for c in cats}
        for c in sorted(cats, key=lambda c: (-(quota[c] - alloc[c]), c))[: n - sum(alloc.values())]:
            alloc[c] += 1
        notes.append(f"{split}: pool {len(pool)}; allocation (proportional, largest remainder) "
                     + "; ".join(f"{c} {alloc[c]}/{sizes[c]}" for c in cats))
        for c in cats:
            cand = [f for f in pool if f["item"].category == c]
            for idx in sorted(rng.choice(len(cand), size=min(alloc[c], len(cand)), replace=False)):
                sample.append(cand[int(idx)])
    sample += sorted([f for f in flips if f["dir"] == "v1pass_v2fail"],
                     key=lambda f: (f["split"], f["item"].id, f["tts"], f["rec"]))
    path = ROOT / "results/phase1/v2_flip_audit.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["seed", "split", "direction", "item_id", "category", "reference_sentence", "target_span",
                     "item_value", "tts", "recognizer", "transcript", "v2_rule", "v2_window", "v2_parsed",
                     "v2_reason", "scorer_commit", "git_commit"])
        for f in sample:
            i, d = f["item"], f["detail"]
            wr.writerow([SEED, f["split"], f["dir"], i.id, i.category, i.written, i.target_span, i.value, f["tts"],
                         f["rec"], f["transcript"], f["rule"], " ".join(d.window), d.parsed, d.reason, tag_commit,
                         start_commit])
    print("\n".join(notes))
    print(f"audit rows: {len(sample)} (v1fail_v2pass {sum(f['dir'] == 'v1fail_v2pass' for f in sample)}; "
          f"v1pass_v2fail {sum(f['dir'] == 'v1pass_v2fail' for f in sample)})")

    # ---- 3. bare-hour sensitivity ----
    S = [f"v2 H1 sensitivity: bare-hour passes counted as failures (Amendment 13.3; {rs.TAG}).",
         f"Scorer v2 tag scorer-v2.0.0 = {tag_commit}; git commit {start_commit}; dirty at start: {'yes' if dirty else 'no'}",
         f"Bootstrap {BOOTSTRAP_RESAMPLES} resamples, seed {BOOTSTRAP_SEED}, same draws and decision rule as report section 7.",
         f"Timestamp: {datetime.now(timezone.utc).isoformat()}", "Command: python -X utf8 scripts/phase1_v2_flips.py",
         "Bare-hour decode: v2 PASS on a dates_times item with an HH:MM value, where the v2 window holds no am/pm token, "
         "no token with minutes (H:MM or H.MM) and fewer than two numeric tokens. Counted as a failure in the "
         "sensitivity tables only.", ""]
    adj_tables = {}
    for split, spec in rs.SPLITS.items():
        items = datas[split]["items"]
        by_id = {i.id: i for i in items}
        bare = [k for k, d in details[split].items() if is_bare_hour_pass(by_id[k[1]], d)]
        adj = dict(tables[split]["v2"])
        for k in bare:
            adj[k] = False
        adj_tables[split] = adj
        o = sum(1 for k in bare if any("clock" in t for t in details[split][k].window))
        S.append(f"## {split}: bare-hour decodes {len(bare)} of {sum(1 for k, d in details[split].items() if d.verdict and by_id[k[1]].category == 'dates_times')} "
                 f"v2 dates_times passes ({len(bare)} of {len(tables[split]['v2'])} decodes); with an o'clock token in the window: {o}")
        for tts in TTS_NAMES:
            S.append(f"  {tts}: " + "; ".join(f"{rec} {sum(1 for k in bare if k[0] == tts and k[2] == rec)}" for rec in RECOGNIZERS))
        by_cat = {c: [i for i in items if i.category == c] for c in CATEGORIES}

        def fam_fail(t, tts, iid, fam):
            return family_fails([t[(tts, iid, r)] for r in FAMILIES[fam]])

        def attr(t, tts, iid):
            return attribution({fam: fam_fail(t, tts, iid, fam) for fam in FAMILIES})

        def h1(label, t, unit, cats):
            rng2 = np.random.default_rng(BOOTSTRAP_SEED)
            draws = {c: (rng2.integers(0, len(by_cat[c]), size=(BOOTSTRAP_RESAMPLES, len(by_cat[c]))) if by_cat[c] else None)
                     for c in cats}
            if unit == "pair":
                fails = {c: np.array([sum(not t[(tts, i.id, rec)] for tts in TTS_NAMES for rec in RECOGNIZERS)
                                      for i in by_cat[c]]) for c in cats}
            else:
                fails = {c: np.array([sum(attr(t, tts, i.id) != "clean" for tts in TTS_NAMES) for i in by_cat[c]])
                         for c in cats}
            totals = np.array([fails[c].sum() for c in cats], dtype=float)
            order = sorted(range(len(cats)), key=lambda k: (-totals[k], cats[k]))
            share = totals[order[:2]].sum() / totals.sum()
            boot = np.zeros((BOOTSTRAP_RESAMPLES, len(cats)))
            for k, c in enumerate(cats):
                boot[:, k] = fails[c][draws[c]].sum(axis=1)
            denom = boot.sum(axis=1)
            shares = np.sort(boot, axis=1)[:, -2:].sum(axis=1) / np.where(denom > 0, denom, 1)
            lo, hi = np.percentile(shares, [2.5, 97.5])
            p = float(np.mean(shares <= 0.5))
            S.append(f"  [{label}] unit {unit}: failures " + "; ".join(f"{c} {int(totals[k])}" for k, c in enumerate(cats))
                     + f"; two worst {cats[order[0]]}, {cats[order[1]]}; share {share:.4f} ({int(totals[order[:2]].sum())}/"
                     f"{int(totals.sum())}); CI [{lo:.4f}, {hi:.4f}]; one-sided p {p:.4f}; H1 "
                     f"{'PASS' if share > 0.5 and p < 0.05 else 'FAIL'}")

        for unit in ("pair", "not-clean"):
            h1("v2 as scored (secondary, Amendment 12)", tables[split]["v2"], unit, PRIMARY_CATEGORIES)
            h1("v2 with bare-hour passes as failures (sensitivity, Amendment 13.3)", adj, unit, PRIMARY_CATEGORIES)
        S.append("")
    Path(ROOT / "results/phase1/v2_h1_sensitivity.txt").write_text("\n".join(S) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(S))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
