"""PREREG Amendment 11 follow-up (exploratory; no scorer change, no rerun, no existing report edited).

Writes, from the stored stage B outputs of the test and final natural splits:

results/phase1/natural_failure_audit.csv   (Amendment 11.2)
    A seeded sample of failing natural-split rows: 10 numbers failures for Piper and 10 for Qwen3-TTS, and 10
    dates_times failures drawn from the pooled TTS rows. A row is one TTS x recognizer x item with recognizer
    whisper-small or moonshine-base and a FAIL verdict (a babble clip fails and has no transcript). For each row:
    reference sentence, transcript, the scorer's parsed value, and a failure reason computed by mirroring the
    scorer's branches. This script does not decide whether a failure is a scorer error.

results/phase1/h1_sensitivity.txt   (Amendment 11.3)
    The H1 primary test of the test and natural reports, recomputed with the same bootstrap, beside three
    sensitivities: (a) all-numeric date items excluded; (b) the Amendment 10.2 false fails counted as passes;
    (c) both. Exploratory; the primary verdicts in the existing reports stand.

Requires a clean git tree and both runs complete.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import re
import sys
from decimal import Decimal, InvalidOperation

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import read_jsonl
from sfbench.normalize.parser import normalize_transcript, score_transcript
from sfbench.phase1 import (
    BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, FAMILIES, PRIMARY_CATEGORIES, RECOGNIZERS, attribution, family_fails,
    git_dirty, runtime_line, source_commit,
)

_spec = importlib.util.spec_from_file_location("phase1_final_report", ROOT / "scripts" / "phase1_final_report.py")
report = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(report)

AUDIT_SEED = 20261215
AUDIT_RECOGNIZERS = ("whisper-small", "moonshine-base")
TTS_NAMES = report.TTS_NAMES
ORDINAL_TARGET = re.compile(r"(?:st|nd|rd|th)$", re.I)
ORDINAL_SPOKEN = re.compile(
    r"\d+(?:st|nd|rd|th)\b|\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|twentieth|thirtieth|"
    r"fortieth|fiftieth|sixtieth|seventieth|eightieth|ninetieth)\b", re.I)


class Split:
    """Items, clips and decodes of one finished run, loaded the same way as phase1_final_report.py."""

    def __init__(self, name: str) -> None:
        spec = report.SPLITS[name]
        self.name = name
        self.path = spec["path"]
        self.sha = report.sha256_file(self.path)
        raw = ROOT / "results" / "raw" / spec["run_dir"]
        self.events = report.rows_of(raw / "events.jsonl")
        starts = [e for e in self.events if e["event"] == "run_start"]
        if any(e.get("items_sha256") != self.sha for e in starts):
            raise SystemExit(f"{name}: items file hash differs from the hash recorded at run start")
        self.commits = sorted({e["commit"] for e in starts})
        self.items = sorted(read_jsonl(self.path), key=lambda item: item.id)
        self.by_cat = {c: [i for i in self.items if i.category == c] for c in report.CATEGORIES}
        self.clips, self.recs = {}, {}
        for row in report.rows_of(raw / "audio_manifest.jsonl"):
            key = (row["tts"], row["item_id"])
            if row["error"] is None or key not in self.clips or self.clips[key]["error"] is not None:
                self.clips[key] = row
        for row in report.rows_of(raw / "recognitions.jsonl"):
            key = (row["tts"], row["item_id"], row["recognizer"])
            if row["error"] is None or key not in self.recs or self.recs[key]["error"] is not None:
                self.recs[key] = row
        for tts in TTS_NAMES:
            for item in self.items:
                clip = self.clips.get((tts, item.id))
                if clip is None:
                    raise SystemExit(f"{name}: missing clip {tts} {item.id}")
                if clip["error"] is None and not clip["babble"]:
                    for rec in RECOGNIZERS:
                        if (tts, item.id, rec) not in self.recs:
                            raise SystemExit(f"{name}: missing recognition {tts} {item.id} {rec}")

    def clip_failed(self, tts: str, item_id: str) -> bool:
        clip = self.clips[(tts, item_id)]
        return clip["error"] is not None or bool(clip["babble"])

    def transcript(self, tts: str, item, rec: str) -> str | None:
        if self.clip_failed(tts, item.id):
            return None
        row = self.recs[(tts, item.id, rec)]
        return None if row["error"] is not None else row["transcript"]

    def table(self, transform=None, only: str | None = None) -> dict[tuple[str, str, str], bool]:
        out = {}
        for tts in TTS_NAMES:
            for item in self.items:
                for rec in RECOGNIZERS:
                    text = self.transcript(tts, item, rec)
                    if text is None:
                        out[(tts, item.id, rec)] = False
                        continue
                    if transform is not None and item.category == only:
                        text = transform(text)
                    out[(tts, item.id, rec)] = bool(score_transcript(text, item))
        return out


def failure_reason(transcript: str, item) -> tuple[str | None, str]:
    """(parsed value, reason) mirroring the scorer's branches for numbers and dates_times."""
    parsed = normalize_transcript(transcript, item)
    shown = "None" if parsed is None else str(parsed)
    if item.category == "numbers":
        if ORDINAL_TARGET.search(item.target_span.strip()) and not ORDINAL_SPOKEN.search(transcript):
            return parsed, "target is an ordinal; no ordinal form in the transcript"
        if parsed is None:
            return parsed, "no value parsed from the transcript"
        try:
            if Decimal(parsed.replace(",", "")) == Decimal(item.value.replace(",", "")):
                return parsed, "REASON NOT DETERMINED: parsed value equals item value"
        except InvalidOperation:
            return parsed, f"parsed value {shown!r} is not numeric"
        return parsed, f"parsed value {shown} != item value {item.value}"
    if item.category == "dates_times":
        if ":" in item.value and re.search(r"\b(?:am|pm)\b", item.target_span, re.I) and not re.search(
                r"\b(?:am|pm|a\s*\.?\s*m\.?|p\s*\.?\s*m\.?)\b", transcript, re.I):
            return parsed, "target has am/pm; no am/pm marker in the transcript"
        if parsed is None:
            return parsed, "no value parsed from the transcript"
        if parsed == item.value:
            return parsed, "REASON NOT DETERMINED: parsed value equals item value"
        return parsed, f"parsed value {shown} != item value {item.value}"
    return parsed, "category not covered by the audit"


def write_audit(natural: Split, out_path: Path, stamp: dict[str, str]) -> list[str]:
    pools: dict[str, list[tuple[str, str, object]]] = {}
    pools["numbers"] = []
    pools["dates_times"] = []
    for cat in ("numbers", "dates_times"):
        for tts in TTS_NAMES:
            for item in natural.by_cat[cat]:
                for rec in AUDIT_RECOGNIZERS:
                    text = natural.transcript(tts, item, rec)
                    if text is None or not score_transcript(text, item):
                        pools[cat].append((tts, rec, item))
    rng = np.random.default_rng(AUDIT_SEED)
    chosen: list[tuple[str, str, str, object]] = []
    for tts in TTS_NAMES:
        pool = [row for row in pools["numbers"] if row[0] == tts]
        for k in sorted(rng.choice(len(pool), size=min(10, len(pool)), replace=False)):
            chosen.append(("numbers", *pool[k]))
    pool = pools["dates_times"]
    for k in sorted(rng.choice(len(pool), size=min(10, len(pool)), replace=False)):
        chosen.append(("dates_times", *pool[k]))

    columns = ["seed", "category", "item_id", "reference_sentence", "target_span", "item_value", "tts", "recognizer",
               "babble_or_error", "transcript", "transcript_repr", "scorer_parsed_value", "failure_reason",
               "all_numeric_date_item", "git_commit", "item_set_fingerprint", "systems", "timestamp"]
    lines = [f"Natural-split failure audit (Amendment 11.2). Seed {AUDIT_SEED}. "
             "No row is labelled as a scorer error here; that reading is for a human."]
    for cat in ("numbers", "dates_times"):
        by_tts = {tts: sum(1 for r in pools[cat] if r[0] == tts) for tts in TTS_NAMES}
        lines.append(f"Pool {cat}: failing whisper-small / moonshine-base rows {len(pools[cat])} "
                     f"(piper {by_tts['piper']}, qwen3-tts {by_tts['qwen3-tts']})")
    with out_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        for cat, tts, rec, item in chosen:
            text = natural.transcript(tts, item, rec)
            if text is None:
                clip = natural.clips[(tts, item.id)]
                state = "synthesis error" if clip["error"] is not None else "babble (not decoded)"
                parsed, reason, shown, rep = "", state, "", ""
            else:
                state = ""
                parsed, reason = failure_reason(text, item)
                shown, rep = text, repr(text)
            numeric = bool(report.ALL_NUMERIC_DATE.match(item.target_span.strip())) if cat == "dates_times" else ""
            writer.writerow([AUDIT_SEED, cat, item.id, item.written, item.target_span, item.value, tts, rec, state,
                             shown, rep, "" if parsed is None else parsed, reason, numeric,
                             stamp["Git commit"], natural.sha, f"{tts}; {rec}", stamp["Timestamp"]])
            lines.append(f"[{cat}] {item.id} | {tts} | {rec} | reference: {item.written!r} | value {item.value} | "
                         f"transcript: {shown!r} | parsed: {parsed!r} | reason: {reason}")
    return lines


def h1_block(w, split: Split, tables: dict[tuple[str, str, str], bool], items_by_cat, unit: str, label: str) -> None:
    def attributed(tts: str, item_id: str) -> str:
        return attribution({fam: family_fails([tables[(tts, item_id, rec)] for rec in members])
                            for fam, members in FAMILIES.items()})

    if unit == "pair":
        fail = {c: np.array([sum(not tables[(t, i.id, r)] for t in TTS_NAMES for r in RECOGNIZERS)
                             for i in items_by_cat[c]]) for c in PRIMARY_CATEGORIES}
    else:
        fail = {c: np.array([sum(attributed(t, i.id) != "clean" for t in TTS_NAMES) for i in items_by_cat[c]])
                for c in PRIMARY_CATEGORIES}
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws = {c: rng.integers(0, len(items_by_cat[c]), size=(BOOTSTRAP_RESAMPLES, len(items_by_cat[c])))
             for c in PRIMARY_CATEGORIES}
    totals = np.array([fail[c].sum() for c in PRIMARY_CATEGORIES], dtype=float)
    order = sorted(range(len(PRIMARY_CATEGORIES)), key=lambda k: (-totals[k], PRIMARY_CATEGORIES[k]))
    share = totals[order[:2]].sum() / totals.sum()
    boot = np.stack([fail[c][draws[c]].sum(axis=1) for c in PRIMARY_CATEGORIES], axis=1).astype(float)
    shares = np.sort(boot, axis=1)[:, -2:].sum(axis=1) / boot.sum(axis=1)
    lo, hi = np.percentile(shares, [2.5, 97.5])
    p_one = float(np.mean(shares <= 0.5))
    verdict = "PASS" if (share > 0.5 and p_one < 0.05) else "FAIL"
    n = "; ".join(f"{c} {len(items_by_cat[c])}" for c in PRIMARY_CATEGORIES)
    w(f"  {label}")
    w(f"    items: {n}")
    w("    failures per category: " + "; ".join(f"{c} {int(totals[k])}" for k, c in enumerate(PRIMARY_CATEGORIES)))
    w(f"    two worst: {PRIMARY_CATEGORIES[order[0]]}, {PRIMARY_CATEGORIES[order[1]]}; share {share:.4f} "
      f"({int(totals[order[:2]].sum())}/{int(totals.sum())}); 95% CI [{lo:.4f}, {hi:.4f}]; one-sided p "
      f"(share <= 0.50) {p_one:.4f}; point > 0.50: {'yes' if share > 0.5 else 'no'}; CI lower > 0.50: "
      f"{'yes' if lo > 0.5 else 'no'}; verdict {verdict}")


def write_sensitivity(splits: list[Split], out_path: Path, stamp: dict[str, str]) -> None:
    out: list[str] = []
    w = out.append
    w("H1 sensitivity analyses (Amendment 11.3). EXPLORATORY, reported beside the primary. The primary verdicts in "
      "results/phase1/test_report.txt and natural_report.txt stand as printed.")
    for k, v in stamp.items():
        w(f"{k}: {v}")
    w(f"Bootstrap: {BOOTSTRAP_RESAMPLES} resamples of items within category, seed {BOOTSTRAP_SEED}; all pairs and both "
      "TTS move together; the two worst categories are re-chosen in every resample; same procedure as report section 7. "
      "Decision rule as in the reports: PASS only if the point estimate exceeds 0.50 and the one-sided bootstrap "
      "p-value (share <= 0.50) is below 0.05.")
    w("Units (Amendment 11.1): 'pair' = failing TTS x recognizer x item (primary); 'not-clean' = TTS x item with some "
      "family failing (sensitivity reading).")
    w("Variants: baseline = as in the report. (a) all-numeric date items (target_span matching "
      r"^\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}$) are removed from dates_times, from the counts and from the resampling. "
      "(b) the Amendment 10.2 false fails are counted as passes: a decode passes if it passes as written or after the "
      "report's two rewrites ('9 p.m.' to '9:00 p.m.' for dates_times; 'Rs' before a digit to the rupee sign for "
      "currency). (c) both (a) and (b).")
    w("Items in data/heldout/ were read from the two files below for scoring only.")
    for split in splits:
        w("")
        w(f"## {split.name} split ({split.path.relative_to(ROOT).as_posix()} sha256 {split.sha}; run commit(s) "
          f"{', '.join(split.commits)}; {len(split.items)} items)")
        base = split.table()
        rew_dates = split.table(report.time_with_minutes, "dates_times")
        rew_cur = split.table(report.rs_as_rupee_sign, "currency")
        sens = dict(base)
        by_id = {i.id: i for i in split.items}
        for key in base:
            cat = by_id[key[1]].category
            if cat == "dates_times":
                sens[key] = base[key] or rew_dates[key]
            elif cat == "currency":
                sens[key] = base[key] or rew_cur[key]
        numeric_ids = {i.id for i in split.by_cat["dates_times"] if report.ALL_NUMERIC_DATE.match(i.target_span.strip())}
        trimmed = {c: [i for i in split.by_cat[c] if i.id not in numeric_ids] for c in PRIMARY_CATEGORIES}
        full = {c: split.by_cat[c] for c in PRIMARY_CATEGORIES}
        w(f"all-numeric date items removed under (a) and (c): {len(numeric_ids)} of {len(split.by_cat['dates_times'])}")
        affected = sum(1 for key in base if not base[key] and sens[key])
        w(f"decodes counted as passes under (b) and (c): {affected}")
        for unit in ("pair", "not-clean"):
            w(f"### unit: {unit}")
            h1_block(w, split, base, full, unit, "baseline")
            h1_block(w, split, base, trimmed, unit, "(a) all-numeric date items excluded")
            h1_block(w, split, sens, full, unit, "(b) Amendment 10.2 false fails counted as passes")
            h1_block(w, split, sens, trimmed, unit, "(c) both")
    out_path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=str(ROOT / "results" / "phase1"))
    args = parser.parse_args()
    ensure_clean_git_tree(root=ROOT)
    stamp = {"Git commit": source_commit(ROOT), "Git dirty at start": "yes" if git_dirty(ROOT) else "no",
             "Item-set fingerprints": "test " + (ROOT / "data" / "items" / "FINGERPRINT").read_text(encoding="utf-8").strip()
             + "; natural 4794fec601a5680d1f79f3e2757d9d037a47bc4fbfa3568df94e8294156b2fee",
             "Systems": "as recorded in the test and natural reports (piper, qwen3-tts, whisper-small, five B100 adapters, "
                        "moonshine-base); stored transcripts only, nothing was re-synthesized or re-decoded",
             "Seed (sampling)": str(AUDIT_SEED), "Seed (primary synthesis)": "20261213",
             "Runtime": runtime_line(), "Timestamp": datetime.now(timezone.utc).isoformat()}
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    test, natural = Split("test"), Split("natural")
    for line in write_audit(natural, out_dir / "natural_failure_audit.csv", stamp):
        print(line)
    write_sensitivity([test, natural], out_dir / "h1_sensitivity.txt", stamp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
