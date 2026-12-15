"""Amendment 14: labelled flip audit copy and refined bare-hour H1 sensitivity (secondary, Amendment 12/13/14).

1. Writes results/phase1/v2_flip_audit_labeled.csv: v2_flip_audit.csv plus columns label and adjudicator. Labels are by
   data-row position (1 = first row after the header) as given by the owner; the labels are Claude's (not blind, not human).
2. Splits the Amendment 13.3 bare-hour decodes by the shape of the window's numeric token and writes
   results/phase1/v2_h1_bare_hour_refined.txt with H1 where only 1-2 digit true bare hours count as failures.
"""

from __future__ import annotations

import collections
import csv
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.normalize import scorer_v2
from sfbench.phase1 import (
    BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, FAMILIES, PRIMARY_CATEGORIES, RECOGNIZERS, attribution, family_fails,
    git_dirty, runtime_line, source_commit,
)
import phase1_v2_rescore as rs
from phase1_v2_flips import is_bare_hour_pass

ADJUDICATOR = "Claude (not blind, not human)"
TTS_NAMES, CATEGORIES = rs.TTS_NAMES, rs.CATEGORIES


def labels_by_row() -> dict[int, str]:
    lab = {n: "correct" for n in range(1, 51)}
    lab[14], lab[36], lab[39] = "false_pass", "ambiguous", "ambiguous"
    lab[51] = "v2_false_fail"
    for n in range(52, 58):
        lab[n] = "v2_correct_v1_false_pass"
    for n in range(58, 64):
        lab[n] = "v2_false_fail"
    for n in range(64, 70):
        lab[n] = "v2_correct_v1_false_pass"
    for n in range(70, 78):
        lab[n] = "v2_false_fail"
    return lab


def shape_of(window: list[str]) -> str:
    nums = [t for t in window if re.fullmatch(r"\d+", t)]
    if len(nums) == 1 and len(nums[0]) <= 2:
        return "1-2 digits"
    if len(nums) == 1 and 3 <= len(nums[0]) <= 4:
        return "3-4 digits"
    return "other"


def main() -> int:
    ensure_clean_git_tree(root=ROOT)
    commit, dirty = source_commit(ROOT), git_dirty(ROOT)
    tag = subprocess.run(["git", "rev-list", "-n", "1", "scorer-v2.0.0"], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    # ---- 1. labels ----
    src = ROOT / "results/phase1/v2_flip_audit.csv"
    with src.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows, fields = list(reader), reader.fieldnames
    lab = labels_by_row()
    assert len(rows) == 77, len(rows)
    assert rows[13]["item_id"] == "natural-dates_times-0028", rows[13]["item_id"]
    assert rows[35]["item_id"] == "dates_times-0097", rows[35]["item_id"]
    assert rows[38]["item_id"] == "phone_id_acronym-0040", rows[38]["item_id"]
    counts = collections.Counter(lab.values())
    expected = {"correct": 47, "false_pass": 1, "ambiguous": 2, "v2_correct_v1_false_pass": 12, "v2_false_fail": 15}
    assert dict(counts) == expected, dict(counts)
    for n, r in enumerate(rows, 1):
        want = "v1fail_v2pass" if n <= 50 else "v1pass_v2fail"
        assert r["direction"] == want, (n, r["direction"])
    with (ROOT / "results/phase1/v2_flip_audit_labeled.csv").open("w", encoding="utf-8", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=fields + ["label", "adjudicator"], lineterminator="\n")
        wr.writeheader()
        for n, r in enumerate(rows, 1):
            wr.writerow({**r, "label": lab[n], "adjudicator": ADJUDICATOR})
    print("labels:", dict(counts))

    # ---- 2. refined bare-hour ----
    S = ["v2 H1 sensitivity, refined bare hours (Amendment 14.1; secondary, Amendment 12).",
         f"Scorer v2 tag scorer-v2.0.0 = {tag}; git commit {commit}; dirty at start: {'yes' if dirty else 'no'}; runtime: {runtime_line()}",
         "Inputs: committed stored transcripts and audio manifests (sha256 in v2_rescore_report.txt). Systems: as recorded for the runs.",
         f"Bootstrap {BOOTSTRAP_RESAMPLES} resamples, seed {BOOTSTRAP_SEED}, same draws and decision rule as report section 7.",
         f"Timestamp: {datetime.now(timezone.utc).isoformat()}", "Command: python -X utf8 scripts/phase1_v2_amendment14.py",
         "Bare-hour decode as in Amendment 13.3 (script is_bare_hour_pass), split by the shape of the window's numeric "
         "token: 1-2 digits (true bare hour), 3-4 digits (hour and minutes run together, e.g. 2110), other (no or longer numeric "
         "token). Only 1-2 digit decodes are counted as failures below; the 13.3 tables stand as printed.", ""]
    for split, spec in rs.SPLITS.items():
        data = rs.load_split(split, spec)
        items, clips, recs = data["items"], data["clips"], data["recs"]
        by_id = {i.id: i for i in items}
        dead = {k for k, r in clips.items() if r["error"] is not None or r["babble"]}
        t2, det = {}, {}
        for tts in TTS_NAMES:
            for item in items:
                for rec in RECOGNIZERS:
                    key = (tts, item.id, rec)
                    row = None if (tts, item.id) in dead else recs[key]
                    if row is None or row["error"] is not None:
                        t2[key] = False
                        continue
                    d = scorer_v2.score_v2_detail(row["transcript"], item)
                    t2[key], det[key] = d.verdict, d
        bare = {k: shape_of(d.window) for k, d in det.items() if is_bare_hour_pass(by_id[k[1]], d)}
        c = collections.Counter(bare.values())
        S.append(f"## {split}: bare-hour decodes {len(bare)}; 1-2 digits {c['1-2 digits']}; 3-4 digits {c['3-4 digits']}; other {c['other']}")
        adj = dict(t2)
        for k, s in bare.items():
            if s == "1-2 digits":
                adj[k] = False
        by_cat = {cat: [i for i in items if i.category == cat] for cat in CATEGORIES}

        def attr(t, tts, iid):
            return attribution({fam: family_fails([t[(tts, iid, r)] for r in FAMILIES[fam]]) for fam in FAMILIES})

        def h1(label, t, unit, cats=PRIMARY_CATEGORIES):
            rng = np.random.default_rng(BOOTSTRAP_SEED)
            draws = {x: rng.integers(0, len(by_cat[x]), size=(BOOTSTRAP_RESAMPLES, len(by_cat[x]))) for x in cats}
            if unit == "pair":
                fails = {x: np.array([sum(not t[(tts, i.id, r)] for tts in TTS_NAMES for r in RECOGNIZERS) for i in by_cat[x]]) for x in cats}
            else:
                fails = {x: np.array([sum(attr(t, tts, i.id) != "clean" for tts in TTS_NAMES) for i in by_cat[x]]) for x in cats}
            totals = np.array([fails[x].sum() for x in cats], dtype=float)
            order = sorted(range(len(cats)), key=lambda k: (-totals[k], cats[k]))
            share = totals[order[:2]].sum() / totals.sum()
            boot = np.stack([fails[x][draws[x]].sum(axis=1) for x in cats], axis=1)
            denom = boot.sum(axis=1)
            shares = np.sort(boot, axis=1)[:, -2:].sum(axis=1) / np.where(denom > 0, denom, 1)
            lo, hi = np.percentile(shares, [2.5, 97.5])
            p = float(np.mean(shares <= 0.5))
            S.append(f"  [{label}] unit {unit}: failures " + "; ".join(f"{x} {int(totals[k])}" for k, x in enumerate(cats))
                     + f"; two worst {cats[order[0]]}, {cats[order[1]]}; share {share:.4f} ({int(totals[order[:2]].sum())}/"
                     f"{int(totals.sum())}); CI [{lo:.4f}, {hi:.4f}]; one-sided p {p:.4f}; H1 "
                     f"{'PASS' if share > 0.5 and p < 0.05 else 'FAIL'}")

        for unit in ("pair", "not-clean"):
            h1("v2 as scored (secondary, Amendment 12)", t2, unit)
            h1("v2 with 1-2 digit bare hours as failures (refined, Amendment 14.1)", adj, unit)
        S.append("")
    (ROOT / "results/phase1/v2_h1_bare_hour_refined.txt").write_text("\n".join(S) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(S))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
