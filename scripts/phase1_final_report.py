"""Write results/phase1/test_report.txt or natural_report.txt from the raw stage B outputs of one split.

Scores the stored transcripts with sfbench.normalize.parser.score_transcript (Amendment 9 scorer, unchanged)
and the Amendment 5.3 attribution rule. Sample 0 only (seed 20261213). Sections 1 to 4 are the dev report's
sections 1 to 4; sections 5 to 7 add the Amendment 10 items and the H1 test. Every number is printed by this
code from the raw files. Requires a clean git tree and a complete run.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import Item, read_jsonl
from sfbench.normalize.parser import score_transcript
from sfbench.phase1 import (
    BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, FAMILIES, HELD_OUT_CATEGORY, PRIMARY_CATEGORIES, PRIMARY_SEED,
    RECOGNIZERS, attribution, family_fails, git_dirty, runtime_line, source_commit,
)

TTS_NAMES = ("piper", "qwen3-tts")
CATEGORIES = PRIMARY_CATEGORIES + (HELD_OUT_CATEGORY,)
INVALID = "INVALID SCORER ON CARRIER SENTENCES (Amendment 10.1): not interpreted"
SPLITS = {
    "test": {"path": ROOT / "data" / "heldout" / "test.jsonl", "run_dir": "phase1_test",
             "out": ROOT / "results" / "phase1" / "test_report.txt", "title": "test split"},
    "natural": {"path": ROOT / "data" / "heldout" / "natural_final.jsonl", "run_dir": "phase1_natural",
                "out": ROOT / "results" / "phase1" / "natural_report.txt", "title": "final natural split"},
}

# Amendment 10.2 false-fail patterns (exploratory only; the scorer is not changed).
TIME_NO_MINUTES = re.compile(r"(?<![\d:.])(1[0-2]|0?[1-9])\s*(a\.?\s?m\.?|p\.?\s?m\.?)(?![A-Za-z0-9])", re.I)
RS_RUPEES = re.compile(r"\bRs\.?\s*(?=\d)")
ALL_NUMERIC_DATE = re.compile(r"^\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}$")


def time_with_minutes(transcript: str) -> str:
    return TIME_NO_MINUTES.sub(lambda m: f"{m.group(1)}:00 {m.group(2)}", transcript)


def rs_as_rupee_sign(transcript: str) -> str:
    return RS_RUPEES.sub("₹", transcript)


def rows_of(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def label(category: str) -> str:
    return f"{category} [{INVALID}]" if category == HELD_OUT_CATEGORY else category


def fmt(successes: int, total: int, lo: float | None = None, hi: float | None = None) -> str:
    rate = 100 * successes / total if total else float("nan")
    text = f"{rate:5.1f}% ({successes}/{total})"
    if lo is not None:
        text += f" [{100 * lo:.1f}, {100 * hi:.1f}]"
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=sorted(SPLITS), required=True)
    parser.add_argument("--out", default=None)
    parser.add_argument("--items-path", default=None, help="test only: score a synthetic run against another items file")
    parser.add_argument("--run-dir", default=None, help="test only: raw run directory name under results/raw")
    args = parser.parse_args()
    spec = dict(SPLITS[args.split])
    if args.items_path:
        spec["path"] = Path(args.items_path)
    if args.run_dir:
        spec["run_dir"] = args.run_dir
    ensure_clean_git_tree(root=ROOT)
    start_commit, start_dirty = source_commit(ROOT), git_dirty(ROOT)
    out_path = Path(args.out) if args.out else spec["out"]

    raw = ROOT / "results" / "raw" / spec["run_dir"]
    manifest_path, results_path, events_path = (raw / "audio_manifest.jsonl", raw / "recognitions.jsonl",
                                                raw / "events.jsonl")
    events = rows_of(events_path)
    starts = [e for e in events if e["event"] == "run_start"]
    items_sha = sha256_file(spec["path"])
    if any(e.get("items_sha256") != items_sha for e in starts):
        print("Items file hash differs from the hash recorded at run start; refusing to report.", file=sys.stderr)
        return 2
    items = sorted(read_jsonl(spec["path"]), key=lambda item: item.id)
    by_cat: dict[str, list[Item]] = {c: [i for i in items if i.category == c] for c in CATEGORIES}
    unknown = [i.id for i in items if i.category not in CATEGORIES]
    if unknown:
        print(f"Items outside the six categories: {unknown[:5]}", file=sys.stderr)
        return 2

    clips: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows_of(manifest_path):
        key = (row["tts"], row["item_id"])
        if row["error"] is None or key not in clips or clips[key]["error"] is not None:
            clips[key] = row
    recs: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows_of(results_path):
        key = (row["tts"], row["item_id"], row["recognizer"])
        if row["error"] is None or key not in recs or recs[key]["error"] is not None:
            recs[key] = row

    problems = []
    for tts in TTS_NAMES:
        for item in items:
            if (tts, item.id) not in clips:
                problems.append(f"missing clip {tts} {item.id}")
    synth_errors = {key for key, row in clips.items() if row["error"] is not None}
    babble = {key for key, row in clips.items() if row["error"] is None and row["babble"]}
    for key, row in clips.items():
        if row["error"] is None and not row["babble"]:
            for rec in RECOGNIZERS:
                if (*key, rec) not in recs:
                    problems.append(f"missing recognition {key} {rec}")
    if problems:
        print(f"Incomplete run, refusing to report ({len(problems)} problems); first few:", file=sys.stderr)
        for p in problems[:10]:
            print("  " + p, file=sys.stderr)
        return 2
    asr_errors = [key for key, row in recs.items() if row["error"] is not None]

    def clip_failed(tts: str, item_id: str) -> bool:
        return (tts, item_id) in synth_errors or (tts, item_id) in babble

    def transcript_of(tts: str, item: Item, rec: str) -> str | None:
        if clip_failed(tts, item.id):
            return None
        row = recs[(tts, item.id, rec)]
        return None if row["error"] is not None else row["transcript"]

    def build(transform=None, only: str | None = None) -> dict[tuple[str, str, str], bool]:
        table: dict[tuple[str, str, str], bool] = {}
        for tts in TTS_NAMES:
            for item in items:
                for rec in RECOGNIZERS:
                    text = transcript_of(tts, item, rec)
                    if text is None:
                        table[(tts, item.id, rec)] = False
                        continue
                    if transform is not None and item.category == only:
                        text = transform(text)
                    table[(tts, item.id, rec)] = bool(score_transcript(text, item))
        return table

    pass_ = build()

    def family_pass(tts: str, item_id: str, family: str, table=None) -> bool:
        table = pass_ if table is None else table
        return not family_fails([table[(tts, item_id, rec)] for rec in FAMILIES[family]])

    def attributed(tts: str, item_id: str, table=None) -> str:
        return attribution({fam: not family_pass(tts, item_id, fam, table) for fam in FAMILIES})

    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws: dict[tuple[str, str], np.ndarray] = {}
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            n = len(by_cat[cat])
            draws[(tts, cat)] = rng.integers(0, n, size=(BOOTSTRAP_RESAMPLES, n)) if n else np.zeros((0, 0), int)

    def ci(tts: str, cat: str, values: list[bool]) -> tuple[float, float] | tuple[None, None]:
        if not values:
            return None, None
        means = np.asarray(values, dtype=float)[draws[(tts, cat)]].mean(axis=1)
        return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))

    versions: dict[str, str] = {}
    for e in events:
        if e["event"] == "tts_loaded":
            versions[e["tts"]] = e["version"]
        if e["event"] == "recognizer_loaded":
            versions[e["recognizer"]] = e["version"]
    seconds: dict[str, float] = {}
    for e in events:
        if e["event"] == "phase_end":
            seconds[e["phase"]] = seconds.get(e["phase"], 0.0) + e["seconds"]
    synth_total = sum(v for k, v in seconds.items() if k.startswith("synth-"))
    asr_total = sum(v for k, v in seconds.items() if k.startswith("asr-"))
    run_end = [e for e in events if e["event"] == "run_end"]
    commits = sorted({e["commit"] for e in starts})
    if args.split == "natural":
        meta = json.loads((ROOT / "results" / "validation" / "natural_final.meta.json").read_text(encoding="utf-8"))
        fingerprint = f"{meta['item_set_fingerprint']} (results/validation/natural_final.meta.json)"
    else:
        fingerprint = (ROOT / "data" / "items" / "FINGERPRINT").read_text(encoding="utf-8").strip() \
            + " (data/items/FINGERPRINT)"

    out: list[str] = []
    w = out.append
    w(f"Phase 1 {spec['title']} report (Amendments 5, 7, 9 and 10)")
    w(f"Split: {spec['title']} only, run once. Sample 0 only (seed {PRIMARY_SEED}). No other split is in this report.")
    w(f"Item-set fingerprint: {fingerprint}")
    w(f"Items file: {spec['path'].resolve().relative_to(ROOT).as_posix() if spec['path'].resolve().is_relative_to(ROOT) else spec['path'].name} sha256 {items_sha}; items scored: {len(items)}")
    w("Items per category: " + "; ".join(f"{c} {len(by_cat[c])}" for c in CATEGORIES))
    w(f"Git commit (report): {start_commit}")
    w(f"Git commit(s) of the run: {', '.join(commits)}")
    w("Git dirty at report start: " + ("yes" if start_dirty else "no"))
    w("Systems:")
    for name in TTS_NAMES + RECOGNIZERS:
        w(f"  {name}: {versions.get(name, 'version not recorded')}")
    w(f"Runtime (report machine): {runtime_line()}")
    w(f"Run-time platform line (from run start): {starts[0]['runtime']}")
    w(f"Seed: {PRIMARY_SEED} for Qwen3-TTS (Python, NumPy, Torch CPU and CUDA reset immediately before each item). "
      "Piper has no seed option.")
    w(f"Bootstrap: {BOOTSTRAP_RESAMPLES} resamples of items within each TTS x category, seed {BOOTSTRAP_SEED}, "
      "percentile 95% CI; one draw per cell shared by all metrics in that cell.")
    w("Decoding: greedy, English, no timestamps; max_new_tokens = 3 x reference token count + 10. Babble: clip longer "
      "than max(3 s, 3 x characters / 15 s) is not decoded and fails for every recognizer. Qwen3-TTS synthesis is "
      "stopped once the generated audio reaches 1.2 x that limit (Amendment 10.4).")
    w("Scoring: sfbench.normalize.parser.score_transcript as validated under PREREG Amendment 9, unchanged. A synthesis "
      f"error counts as a failure for every recognizer; recognizer errors count as failures. Synthesis errors: "
      f"{len(synth_errors)}; recognizer errors: {len(asr_errors)}.")
    w("Families (Amendment 5.3): whisper = whisper-small + five B100 adapters (family fails if at least half of its six "
      "members fail); moonshine = moonshine-base. Attribution: TTS = every family fails; recognizer = at least one "
      "passes and one fails; clean = every family passes.")
    w(f"phone_id_acronym: {INVALID}. Its numbers are printed for completeness and are excluded from every primary "
      "metric and from the H1 test.")
    w(f"Audio manifest: results/raw/{spec['run_dir']}/audio_manifest.jsonl sha256 {sha256_file(manifest_path)} "
      f"({len(clips)} clips). Recognitions: sha256 {sha256_file(results_path)} ({len(recs)} decodes). Audio and raw "
      "files stay local on the run machine and are not committed.")
    wall = f"{run_end[0]['seconds']:.0f} s ({run_end[0]['seconds'] / 3600:.2f} h)" if run_end else "run_end not recorded"
    w(f"Run time (event log): synthesis {synth_total:.0f} s ({synth_total / 3600:.2f} h), recognition "
      f"{asr_total:.0f} s ({asr_total / 3600:.2f} h), sum of phases {(synth_total + asr_total) / 3600:.2f} h; "
      f"run_start to run_end wall time {wall} (includes model loads).")
    for phase, value in sorted(seconds.items()):
        w(f"  {phase}: {value:.0f} s")
    w(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    exe = Path(sys.executable)
    w("Command: " + (exe.relative_to(ROOT).as_posix() if exe.is_relative_to(ROOT) else exe.name)
      + f" scripts/phase1_final_report.py --split {args.split}")
    w("Phoneme error rate: not computed. Dev results informed engineering only; no rule changed after seeing this split.")
    w("")

    # ---- 1 ----
    w("## 1. Pass rate by TTS x recognizer x category (rate (passes/items) [95% CI])")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            w(f"### {tts} | {label(cat)} | n={len(by_cat[cat])}")
            for rec in RECOGNIZERS:
                v = [pass_[(tts, item.id, rec)] for item in by_cat[cat]]
                lo, hi = ci(tts, cat, v)
                w(f"  {rec:22s} {fmt(sum(v), len(v), lo, hi)}")
    w("")

    # ---- 2 ----
    w("## 2. Family-level pass rates by TTS x category")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            n = len(by_cat[cat])
            parts = []
            for fam in FAMILIES:
                v = [family_pass(tts, item.id, fam) for item in by_cat[cat]]
                lo, hi = ci(tts, cat, v)
                parts.append(f"{fam} {fmt(sum(v), n, lo, hi)}")
            v = [attributed(tts, item.id) == "clean" for item in by_cat[cat]]
            lo, hi = ci(tts, cat, v)
            parts.append(f"all families {fmt(sum(v), n, lo, hi)}")
            w(f"  {tts:10s} {label(cat)} | " + " | ".join(parts))
    w("")

    # ---- 3 ----
    w("## 3. Attribution counts by TTS x category (Amendment 5.3)")
    w("  tts | category | n | TTS-attributed | recognizer-attributed | clean")
    attr_counts: dict[tuple[str, str], dict[str, int]] = {}
    for tts in TTS_NAMES:
        totals = {"tts": 0, "recognizer": 0, "clean": 0}
        for cat in CATEGORIES:
            counts = {"tts": 0, "recognizer": 0, "clean": 0}
            for item in by_cat[cat]:
                counts[attributed(tts, item.id)] += 1
            attr_counts[(tts, cat)] = counts
            w(f"  {tts} | {label(cat)} | {len(by_cat[cat])} | {counts['tts']} | {counts['recognizer']} | {counts['clean']}")
            if cat in PRIMARY_CATEGORIES:
                for key in totals:
                    totals[key] += counts[key]
        n = sum(len(by_cat[c]) for c in PRIMARY_CATEGORIES)
        w(f"  {tts} | five primary categories pooled | {n} | {totals['tts']} | {totals['recognizer']} | {totals['clean']}")
    w("")

    # ---- 4 ----
    w("## 4. Babble and truncation per TTS")
    w("Babble = clip over the Amendment 7.2 limit (not decoded). Synthesis errors are separate. 'Decode-cap hits' are "
      "recognizer decodes that stopped at max_new_tokens (Whisper: new tokens reached the cap; Moonshine: no "
      "end-of-text token). The preregistration defines no other TTS-side truncation.")
    for tts in TTS_NAMES:
        nb = sum(1 for item in items if (tts, item.id) in babble)
        ne = sum(1 for item in items if (tts, item.id) in synth_errors)
        w(f"  {tts}: babble {nb}/{len(items)} ({100 * nb / len(items):.2f}%), synthesis errors {ne}")
        if tts == "qwen3-tts":
            stops = [row.get("qwen_stop") or {} for key, row in clips.items() if key[0] == tts and row["error"] is None]
            stopped = sum(1 for s in stops if s.get("stopped"))
            w(f"    Amendment 10.4 stop reached (generated audio at or past 1.2 x limit): {stopped}/{len(stops)} clips")
            by_c = {c: sum(1 for item in by_cat[c] if (tts, item.id) in babble) for c in CATEGORIES}
            w("    babble by category: " + "; ".join(f"{label(c) if c == HELD_OUT_CATEGORY else c} {by_c[c]}" for c in CATEGORIES))
        else:
            by_c = {c: sum(1 for item in by_cat[c] if (tts, item.id) in babble) for c in CATEGORIES}
            w("    babble by category: " + "; ".join(f"{label(c) if c == HELD_OUT_CATEGORY else c} {by_c[c]}" for c in CATEGORIES))
        for rec in RECOGNIZERS:
            decodes = [r for key, r in recs.items() if key[0] == tts and key[2] == rec and r["error"] is None]
            hits = sum(1 for r in decodes if r["hit_cap"])
            unknown_hits = sum(1 for r in decodes if r["hit_cap"] is None)
            w(f"    {rec:22s} decodes {len(decodes)}; decode-cap hits {hits}"
              + (f"; hit_cap not recorded {unknown_hits}" if unknown_hits else ""))
    w("")

    # ---- 5. Amendment 10.2 ----
    w("## 5. Amendment 10.2: known false-fail patterns and exploratory sensitivity (EXPLORATORY; no scorer change)")
    w("Pattern A (dates_times): a 12-hour time written without minutes, such as '9 p.m.'. Pattern B (currency): 'Rs' "
      "written for rupees. For each decode, the transcript is rewritten only inside this analysis ('9 p.m.' to "
      "'9:00 p.m.'; 'Rs' before a digit to the rupee sign) and scored by the same unchanged scorer. 'Affected' = the "
      "primary verdict is FAIL and the rewritten transcript passes. 'Pattern present' counts decodes whose transcript "
      "matches the pattern at all. Sensitivity rate = primary passes + affected decodes (a decode passes if it passes as written or after the rewrite). Primary rates are the ones in "
      "sections 1 and 2; the sensitivity rates are exploratory and replace nothing.")
    rewritten = {"dates_times": build(time_with_minutes, "dates_times"), "currency": build(rs_as_rupee_sign, "currency")}
    # Sensitivity verdict = primary pass OR rewritten pass, so a decode never goes from pass to fail.
    sens = {cat: {key: pass_[key] or table[key] for key in pass_} for cat, table in rewritten.items()}
    patterns = {"dates_times": TIME_NO_MINUTES, "currency": RS_RUPEES}
    for cat in ("dates_times", "currency"):
        w(f"### {cat} (pattern {'A' if cat == 'dates_times' else 'B'}), n={len(by_cat[cat])}")
        broken = sum(1 for tts in TTS_NAMES for item in by_cat[cat] for rec in RECOGNIZERS
                     if pass_[(tts, item.id, rec)] and not rewritten[cat][(tts, item.id, rec)])
        w(f"  Decodes that pass as written but would fail after the rewrite (ignored: the sensitivity verdict is "
          f"primary pass OR rewritten pass): {broken}")
        w("  tts | recognizer | pattern present | affected (false fails) | primary rate | sensitivity rate")
        for tts in TTS_NAMES:
            for rec in RECOGNIZERS:
                present = affected = prim = sens_pass = 0
                for item in by_cat[cat]:
                    text = transcript_of(tts, item, rec)
                    if text is not None and patterns[cat].search(text):
                        present += 1
                    p0, p1 = pass_[(tts, item.id, rec)], sens[cat][(tts, item.id, rec)]
                    prim += p0
                    sens_pass += p1
                    affected += (not p0) and p1
                n = len(by_cat[cat])
                w(f"  {tts} | {rec} | {present} | {affected} | {fmt(prim, n)} | {fmt(sens_pass, n)}")
        w("  Family-level and all-families pass rates, primary then sensitivity:")
        for tts in TTS_NAMES:
            n = len(by_cat[cat])
            cells = []
            for fam in FAMILIES:
                a = sum(family_pass(tts, item.id, fam) for item in by_cat[cat])
                b = sum(family_pass(tts, item.id, fam, sens[cat]) for item in by_cat[cat])
                cells.append(f"{fam} {fmt(a, n)} -> {fmt(b, n)}")
            a = sum(attributed(tts, item.id) == "clean" for item in by_cat[cat])
            b = sum(attributed(tts, item.id, sens[cat]) == "clean" for item in by_cat[cat])
            cells.append(f"all families {fmt(a, n)} -> {fmt(b, n)}")
            w(f"  {tts:10s} " + " | ".join(cells))
    w("")

    # ---- 6. Amendment 10.3 ----
    dated = by_cat["dates_times"]
    numeric_dates = [i for i in dated if ALL_NUMERIC_DATE.match(i.target_span.strip())]
    w("## 6. Amendment 10.3: all-numeric date items")
    w("All-numeric dates such as 01/07/2025 fail even when reproduced exactly (preregistered ambiguity rule), so "
      "such items pass only if the TTS speaks the date in words. An item is counted here if its target_span matches "
      r"^\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}$.")
    w(f"  all-numeric date items: {len(numeric_dates)} of {len(dated)} dates_times items")
    for tts in TTS_NAMES:
        ok = sum(1 for i in numeric_dates if attributed(tts, i.id) == "clean")
        w(f"  {tts}: of those, pass for every family {ok}/{len(numeric_dates)}")
    w("")

    # ---- 7. H1 ----
    w("## 7. H1 primary test (PREREG, H1)")
    w("Quoted: \"The primary test is whether the two worst categories account for more than 50% of all round-trip "
      "failures, pooled over pairs. The tested share must be greater than 0.50.\" Scope: the five primary categories; "
      "phone_id_acronym is excluded.")
    w("Reading used (stated because the text leaves it open): a round-trip failure is one failing TTS x recognizer x "
      "item combination (14 pairs per item; babble and synthesis errors fail every recognizer); the two worst "
      "categories are the two with the most failures; share = their failures / failures in all five categories. "
      "CI and p-value: items resampled within category with all pairs and both TTS moving together, "
      f"{BOOTSTRAP_RESAMPLES} resamples, seed {BOOTSTRAP_SEED}; the two worst categories are re-chosen in every "
      "resample. Decision: PASS only if the point estimate exceeds 0.50 and the one-sided bootstrap p-value "
      "(share <= 0.50) is below 0.05 (single hypothesis; Amendment 5.1 withdrew H2 to H4, so no Holm adjustment).")
    h1_rng = np.random.default_rng(BOOTSTRAP_SEED)
    h1_draws = {cat: (h1_rng.integers(0, len(by_cat[cat]), size=(BOOTSTRAP_RESAMPLES, len(by_cat[cat])))
                      if by_cat[cat] else None) for cat in PRIMARY_CATEGORIES}

    def h1(item_failures: dict[str, np.ndarray], unit: str) -> None:
        totals = np.array([item_failures[c].sum() for c in PRIMARY_CATEGORIES], dtype=float)
        order = sorted(range(len(PRIMARY_CATEGORIES)), key=lambda k: (-totals[k], PRIMARY_CATEGORIES[k]))
        share = totals[order[:2]].sum() / totals.sum() if totals.sum() else float("nan")
        boot = np.zeros((BOOTSTRAP_RESAMPLES, len(PRIMARY_CATEGORIES)))
        for k, cat in enumerate(PRIMARY_CATEGORIES):
            if h1_draws[cat] is not None:
                boot[:, k] = item_failures[cat][h1_draws[cat]].sum(axis=1)
        denom = boot.sum(axis=1)
        top2 = np.sort(boot, axis=1)[:, -2:].sum(axis=1)
        shares = np.where(denom > 0, top2 / np.where(denom > 0, denom, 1), np.nan)
        lo, hi = np.nanpercentile(shares, [2.5, 97.5])
        p_one = float(np.nanmean(shares <= 0.5))
        verdict = "PASS" if (share > 0.5 and p_one < 0.05) else "FAIL"
        w(f"  Failures per category ({unit}): " + "; ".join(
            f"{c} {int(totals[k])}" for k, c in enumerate(PRIMARY_CATEGORIES)))
        w(f"  Two worst categories: {PRIMARY_CATEGORIES[order[0]]}, {PRIMARY_CATEGORIES[order[1]]}")
        w(f"  Share of all failures in the two worst categories: {share:.4f} ({int(totals[order[:2]].sum())}/"
          f"{int(totals.sum())}); 95% CI [{lo:.4f}, {hi:.4f}]; one-sided bootstrap p (share <= 0.50) = {p_one:.4f}")
        w(f"  Point estimate > 0.50: {'yes' if share > 0.5 else 'no'}; CI lower bound > 0.50: "
          f"{'yes' if lo > 0.5 else 'no'}; H1 primary test: {verdict}")

    pair_fail = {cat: np.array([sum(not pass_[(tts, item.id, rec)] for tts in TTS_NAMES for rec in RECOGNIZERS)
                                for item in by_cat[cat]]) for cat in PRIMARY_CATEGORIES}
    w("### 7.1 Primary reading: failures counted over the 14 TTS x recognizer pairs")
    h1(pair_fail, "pair-item failures")
    fam_fail = {cat: np.array([sum(attributed(tts, item.id) != "clean" for tts in TTS_NAMES)
                               for item in by_cat[cat]]) for cat in PRIMARY_CATEGORIES}
    w("### 7.2 Sensitivity reading, reported beside 7.1 and not substituted for it: failures counted as TTS x item "
      "units that are not clean under Amendment 5.3 (some family fails)")
    h1(fam_fail, "TTS-item failures")
    w("### 7.3 Secondary descriptive results (H1 text), using the Amendment 5.3 attribution")
    w("  The H1 text defines TTS and recognizer faults over 4 TTS outputs per item; Amendment 5.3 replaced that with "
      "the family rule, which is used here. Shares are within attributed failures (TTS-attributed + "
      "recognizer-attributed, both TTS pooled).")
    tts_share_hits = rec_share_hits = 0
    attributed_total = fail_total = 0
    for cat in PRIMARY_CATEGORIES:
        t = sum(attr_counts[(tts, cat)]["tts"] for tts in TTS_NAMES)
        r = sum(attr_counts[(tts, cat)]["recognizer"] for tts in TTS_NAMES)
        attributed_total += t + r
        fail_total += t + r
        if t + r:
            w(f"  {cat}: TTS-fault share {100 * t / (t + r):.1f}% ({t}/{t + r}); recognizer-fault share "
              f"{100 * r / (t + r):.1f}% ({r}/{t + r})")
            tts_share_hits += (t / (t + r) >= 0.6)
            rec_share_hits += (r / (t + r) >= 0.6)
        else:
            w(f"  {cat}: no attributed failures")
    w(f"  At least one category with TTS-fault share >= 60%: {'yes' if tts_share_hits else 'no'}")
    w(f"  At least one category with recognizer-fault share >= 60%: {'yes' if rec_share_hits else 'no'}")
    w("  Unattributed share of all failures: 0.0% (0/" + str(fail_total) + "); under Amendment 5.3 every failure is "
      "TTS- or recognizer-attributed, so the criterion 'below 50%' holds by construction.")
    w("")

    text = "\n".join(out) + "\n"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
