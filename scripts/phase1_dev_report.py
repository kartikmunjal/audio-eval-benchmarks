"""Write results/phase1/dev_report.txt from the raw stage B outputs (dev split only).

Every number is computed here from results/raw/<run-dir>/ (written by phase1_dev_run.py) with the
Amendment 9 scorer sfbench.normalize.parser.score_transcript (rescoring the stored transcripts once; nothing
is re-synthesized or re-decoded) and the Amendment 5 attribution rule. The appendix repeats the pass counts and
attribution with the superseded pre-Amendment-8 scorer, loaded from git commit FROZEN_SCORER_COMMIT.
The primary analysis is sample 0 (seed 20261213); samples 1 and 2 are used only for the
sampling-variance table. Requires a clean git tree and a complete run.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import Item, read_jsonl
from sfbench.normalize.parser import entity_key, score_transcript  # noqa: F401 (entity_key used in appendix)
from sfbench.phase1 import (
    B100_MEMBERS, BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, FAMILIES, HELD_OUT_CATEGORY, PRIMARY_CATEGORIES,
    RECOGNIZERS, SAMPLE_SEEDS, attribution, family_fails, git_dirty, runtime_line, source_commit,
)

DEV_PATH = ROOT / "data" / "items" / "dev.jsonl"
TTS_NAMES = ("piper", "qwen3-tts")
CATEGORIES = PRIMARY_CATEGORIES + (HELD_OUT_CATEGORY,)
N_SAMPLES = len(SAMPLE_SEEDS)
FROZEN_SCORER_COMMIT = "24752b6"  # main when stage B started: score_transcript before Amendments 8 and 9
PARSER_PATH = "src/sfbench/normalize/parser.py"


def load_frozen_scorer():
    """Load the pre-Amendment-8 parser from git history (read-only; the working tree is not touched)."""
    source = subprocess.run(["git", "show", f"{FROZEN_SCORER_COMMIT}:{PARSER_PATH}"], cwd=ROOT, check=True,
                            capture_output=True).stdout
    blob = subprocess.run(["git", "rev-parse", f"{FROZEN_SCORER_COMMIT}:{PARSER_PATH}"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()
    spec = importlib.util.spec_from_loader("sfbench_frozen_parser", loader=None)
    module = importlib.util.module_from_spec(spec)
    exec(compile(source.decode("utf-8"), f"{FROZEN_SCORER_COMMIT}:{PARSER_PATH}", "exec"), module.__dict__)
    return module, blob


def rows_of(path: Path) -> list[dict[str, Any]]:
    out = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                out.append(json.loads(line))
    return out


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def label(category: str) -> str:
    return category + " (held-out family, not primary)" if category == HELD_OUT_CATEGORY else category


def fmt(successes: int, total: int, lo: float | None = None, hi: float | None = None) -> str:
    rate = 100 * successes / total if total else float("nan")
    text = f"{rate:5.1f}% ({successes}/{total})"
    if lo is not None:
        text += f" [{100 * lo:.1f}, {100 * hi:.1f}]"
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", default="phase1_dev")
    parser.add_argument("--out", default=str(ROOT / "results" / "phase1" / "dev_report.txt"))
    args = parser.parse_args()
    ensure_clean_git_tree(root=ROOT)

    raw = ROOT / "results" / "raw" / args.run_dir
    manifest_path, results_path, events_path = (raw / "audio_manifest.jsonl", raw / "recognitions.jsonl",
                                                raw / "events.jsonl")
    events = rows_of(events_path)
    starts = [e for e in events if e["event"] == "run_start"]
    limit = starts[0].get("limit")
    items = sorted(read_jsonl(DEV_PATH), key=lambda item: item.id)
    if limit is not None:
        seen: dict[str, int] = {}
        kept = []
        for item in items:
            seen[item.category] = seen.get(item.category, 0) + 1
            if seen[item.category] <= limit:
                kept.append(item)
        items = kept
    by_id = {item.id: item for item in items}
    by_cat: dict[str, list[Item]] = {c: [i for i in items if i.category == c] for c in CATEGORIES}

    # ---- load raw outputs (last successful row per key wins) ----
    clips: dict[tuple[str, int, str], dict[str, Any]] = {}
    for row in rows_of(manifest_path):
        key = (row["tts"], row["sample"], row["item_id"])
        if row["error"] is None or key not in clips or clips[key]["error"] is not None:
            clips[key] = row
    recs: dict[tuple[str, int, str, str], dict[str, Any]] = {}
    for row in rows_of(results_path):
        key = (row["tts"], row["sample"], row["item_id"], row["recognizer"])
        if row["error"] is None or key not in recs or recs[key]["error"] is not None:
            recs[key] = row

    # ---- completeness: refuse to report on partial data ----
    problems = []
    for tts in TTS_NAMES:
        for k in range(N_SAMPLES):
            for item in items:
                if (tts, k, item.id) not in clips:
                    problems.append(f"missing clip {tts} s{k} {item.id}")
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

    # ---- item-level pass tables ----
    def clip_failed(tts: str, k: int, item_id: str) -> bool:
        key = (tts, k, item_id)
        return key in synth_errors or key in babble

    def build_pass(scorer) -> dict[tuple[str, int, str, str], bool]:
        table: dict[tuple[str, int, str, str], bool] = {}
        for tts in TTS_NAMES:
            for k in range(N_SAMPLES):
                for item in items:
                    for rec in RECOGNIZERS:
                        if clip_failed(tts, k, item.id):
                            table[(tts, k, item.id, rec)] = False
                            continue
                        row = recs[(tts, k, item.id, rec)]
                        table[(tts, k, item.id, rec)] = (row["error"] is None and
                                                         bool(scorer(row["transcript"], item)))
        return table

    pass_ = build_pass(score_transcript)

    def family_pass(tts: str, k: int, item_id: str, family: str, table=None) -> bool:
        table = pass_ if table is None else table
        return not family_fails([table[(tts, k, item_id, rec)] for rec in FAMILIES[family]])

    def attributed(tts: str, k: int, item_id: str, table=None) -> str:
        return attribution({fam: not family_pass(tts, k, item_id, fam, table) for fam in FAMILIES})

    # ---- bootstrap (items resampled within each TTS x category; same draw for all metrics in a cell) ----
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws: dict[tuple[str, str], np.ndarray] = {}
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            n = len(by_cat[cat])
            draws[(tts, cat)] = rng.integers(0, n, size=(BOOTSTRAP_RESAMPLES, n)) if n else np.zeros((0, 0), int)

    def ci(tts: str, cat: str, values: list[bool]) -> tuple[float, float]:
        v = np.asarray(values, dtype=float)
        means = v[draws[(tts, cat)]].mean(axis=1)
        return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))

    # ---- provenance ----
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
    commits = sorted({e["commit"] for e in starts})
    fingerprint = (ROOT / "data" / "items" / "FINGERPRINT").read_text(encoding="utf-8").strip()

    out: list[str] = []
    w = out.append
    w("Phase 1 dev report (Amendments 5, 7 and 9)" + ("  [DRY RUN, NOT A RESULT]" if limit is not None else ""))
    w("Split: dev only. The test and natural splits and data/heldout/ were not run or read.")
    w(f"Item-set fingerprint (data/items/FINGERPRINT): {fingerprint}")
    w(f"Dev items file: data/items/dev.jsonl sha256 {sha256_file(DEV_PATH)}; items scored: {len(items)}")
    w(f"Git commit (report): {source_commit(ROOT)}")
    w(f"Git commit(s) of the run: {', '.join(commits)}")
    w("Git dirty: " + ("yes" if git_dirty(ROOT) else "no"))
    w("Systems:")
    for name in TTS_NAMES + RECOGNIZERS:
        w(f"  {name}: {versions.get(name, 'version not recorded')}")
    w(f"Runtime: {runtime_line()}")
    w(f"Run-time platform line (from run start): {starts[0]['runtime']}")
    w(f"Seeds: samples 0, 1, 2 use {SAMPLE_SEEDS[0]}, {SAMPLE_SEEDS[1]}, {SAMPLE_SEEDS[2]} for Qwen3-TTS "
      "(Python, NumPy, Torch CPU and CUDA reset immediately before each item). Piper has no seed option, "
      "so its three samples are independent unseeded draws.")
    w(f"Bootstrap: {BOOTSTRAP_RESAMPLES} resamples of items within each TTS x category, seed {BOOTSTRAP_SEED}, "
      "percentile 95% CI; one draw per cell shared by all metrics in that cell.")
    w("Decoding: greedy, English, no timestamps; max_new_tokens = 3 x reference token count + 10. "
      "Babble: clip longer than max(3 s, 3 x characters / 15 s) is not decoded and fails for every recognizer.")
    w("Scoring: sfbench.normalize.parser.score_transcript as validated under PREREG Amendment 9 (stored transcripts "
      "rescored once; the superseded pre-Amendment-8 scorer is in the appendix). A synthesis error counts as a failure for "
      f"every recognizer; recognizer errors count as failures. Synthesis errors: {len(synth_errors)}; "
      f"recognizer errors: {len(asr_errors)}.")
    w("Families (Amendment 5.3): whisper = whisper-small + five B100 adapters (family fails if at least half of "
      "its six members fail); moonshine = moonshine-base. Attribution: TTS = every family fails; "
      "recognizer = at least one passes and one fails; clean = every family passes.")
    w(f"Audio manifest: results/raw/{args.run_dir}/audio_manifest.jsonl sha256 {sha256_file(manifest_path)} "
      f"({len(clips)} clips). Recognitions: sha256 {sha256_file(results_path)} ({len(recs)} decodes). "
      "Audio and raw files stay local on the run machine and are not committed.")
    w(f"Run time (from event log; sums of per-phase wall seconds, excluding model load): synthesis {synth_total:.0f} s "
      f"({synth_total / 3600:.2f} h), recognition {asr_total:.0f} s ({asr_total / 3600:.2f} h), "
      f"total {(synth_total + asr_total) / 3600:.2f} h.")
    for phase, value in sorted(seconds.items()):
        w(f"  {phase}: {value:.0f} s")
    w(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    w("Command: " + Path(sys.executable).relative_to(ROOT).as_posix() + " scripts/phase1_dev_report.py"
      + (f" --run-dir {args.run_dir}" if args.run_dir != "phase1_dev" else ""))
    w("Phoneme error rate: not computed in this report. Any PER reported elsewhere is exploratory (Amendment 5.2).")
    w("The primary analysis uses sample 0 only. Dev results may inform engineering only (PREREG stop rules).")
    w("")

    # ---- 1. pass rate per TTS x recognizer x category ----
    w("## 1. Pass rate by TTS x recognizer x category (sample 0; rate (passes/items) [95% CI])")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            w(f"### {tts} | {label(cat)} | n={len(by_cat[cat])}")
            for rec in RECOGNIZERS:
                v = [pass_[(tts, 0, item.id, rec)] for item in by_cat[cat]]
                lo, hi = ci(tts, cat, v)
                w(f"  {rec:22s} {fmt(sum(v), len(v), lo, hi)}")
    w("")

    # ---- 2. family-level pass rates ----
    w("## 2. Family-level pass rates by TTS x category (sample 0)")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            n = len(by_cat[cat])
            parts = []
            for fam in FAMILIES:
                v = [family_pass(tts, 0, item.id, fam) for item in by_cat[cat]]
                lo, hi = ci(tts, cat, v)
                parts.append(f"{fam} {fmt(sum(v), n, lo, hi)}")
            v = [attributed(tts, 0, item.id) == "clean" for item in by_cat[cat]]
            lo, hi = ci(tts, cat, v)
            parts.append(f"all families {fmt(sum(v), n, lo, hi)}")
            w(f"  {tts:10s} {label(cat):52s} " + " | ".join(parts))
    w("")

    # ---- 3. attribution ----
    w("## 3. Attribution counts by TTS x category (sample 0; Amendment 5.3)")
    w("  tts | category | n | TTS-attributed | recognizer-attributed | clean")
    for tts in TTS_NAMES:
        totals = {"tts": 0, "recognizer": 0, "clean": 0}
        for cat in CATEGORIES:
            counts = {"tts": 0, "recognizer": 0, "clean": 0}
            for item in by_cat[cat]:
                counts[attributed(tts, 0, item.id)] += 1
            n = len(by_cat[cat])
            w(f"  {tts} | {label(cat)} | {n} | {counts['tts']} | {counts['recognizer']} | {counts['clean']}")
            if cat in PRIMARY_CATEGORIES:
                for key in totals:
                    totals[key] += counts[key]
        n = sum(len(by_cat[c]) for c in PRIMARY_CATEGORIES)
        w(f"  {tts} | five primary categories pooled | {n} | {totals['tts']} | {totals['recognizer']} | {totals['clean']}")
    w("")

    # ---- 4. babble and truncation ----
    w("## 4. Babble and truncation per TTS")
    w("Babble = clip over the Amendment 7.2 limit (not decoded). Synthesis errors are separate. The preregistration "
      "does not define TTS-side truncation beyond babble; 'decode-cap hits' below are recognizer decodes that "
      "stopped at max_new_tokens (Whisper: new tokens reached the cap; Moonshine: no end-of-text token).")
    for tts in TTS_NAMES:
        per_sample = []
        for k in range(N_SAMPLES):
            nb = sum(1 for item in items if (tts, k, item.id) in babble)
            ne = sum(1 for item in items if (tts, k, item.id) in synth_errors)
            per_sample.append(f"s{k}: babble {nb}/{len(items)}, errors {ne}")
        total_b = sum(1 for key in babble if key[0] == tts)
        w(f"  {tts}: " + "; ".join(per_sample) + f"; all samples babble {total_b}/{N_SAMPLES * len(items)}"
          f" ({100 * total_b / (N_SAMPLES * len(items)):.2f}%)")
        for rec in RECOGNIZERS:
            decodes = [r for key, r in recs.items() if key[0] == tts and key[3] == rec and r["error"] is None]
            hits = sum(1 for r in decodes if r["hit_cap"])
            unknown = sum(1 for r in decodes if r["hit_cap"] is None)
            w(f"    {rec:22s} decodes {len(decodes)}; decode-cap hits {hits}"
              + (f"; hit_cap not recorded {unknown}" if unknown else ""))
    w("")

    # ---- 5. sampling variance ----
    w("## 5. Sampling variance: share of items whose family-level pass/fail differs across the three samples")
    w("  An item changes for a family if that family's pass/fail is not the same in all three samples.")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            n = len(by_cat[cat])
            changed = {fam: 0 for fam in FAMILIES}
            any_change = 0
            for item in by_cat[cat]:
                flags = []
                for fam in FAMILIES:
                    outcomes = {family_pass(tts, k, item.id, fam) for k in range(N_SAMPLES)}
                    flag = len(outcomes) > 1
                    changed[fam] += flag
                    flags.append(flag)
                any_change += any(flags)
            parts = [f"{fam} {fmt(changed[fam], n)}" for fam in FAMILIES] + [f"any family {fmt(any_change, n)}"]
            w(f"  {tts:10s} {label(cat):52s} " + " | ".join(parts))
    w("")

    # ---- 6. B100 seed agreement ----
    w("## 6. Agreement among the five B100 seeds: share of items where all five give the same pass/fail")
    w("  sample 0 | all three samples pooled (item x sample units)")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            n = len(by_cat[cat])
            agree0 = sum(1 for item in by_cat[cat]
                         if len({pass_[(tts, 0, item.id, r)] for r in B100_MEMBERS}) == 1)
            agree_all = sum(1 for item in by_cat[cat] for k in range(N_SAMPLES)
                            if len({pass_[(tts, k, item.id, r)] for r in B100_MEMBERS}) == 1)
            w(f"  {tts:10s} {label(cat):52s} {fmt(agree0, n)} | {fmt(agree_all, n * N_SAMPLES)}")
    w("")

    # ---- 7. currency diagnostics ----
    w("## 7. Currency diagnostics")
    w("(a) Share of currency decodes whose transcript contains no digit character, that is, the amount is written "
      "in words (or not at all) rather than digits. Sample 0, non-babble clips with a recognizer output; "
      "rate (count/decodes). The share counts transcripts, not scorer outcomes.")
    for tts in TTS_NAMES:
        for rec in RECOGNIZERS:
            decodes = words = 0
            for item in by_cat["currency"]:
                if clip_failed(tts, 0, item.id):
                    continue
                row = recs[(tts, 0, item.id, rec)]
                if row["error"] is not None:
                    continue
                decodes += 1
                words += not re.search(r"\d", row["transcript"])
            w(f"  {tts:10s} {rec:22s} {fmt(words, decodes)}")
    w("(b) Scorer note: the validated scorer's known errors are false fails on currency (results/validation/"
      "carrier_round2.txt: fresh round 2 gate passed at 100.00%; the Amendment 8 rerun is reported separately at "
      "96.99% pooled, with currency 92.38% and all eight disagreements false fails on currency). Currency failure "
      "rates in sections 1 to 3 may therefore be slightly overstated. No correction is applied.")
    w("")

    # ---- Appendix: superseded scorer ----
    frozen, frozen_blob = load_frozen_scorer()
    old = build_pass(frozen.score_transcript)
    w("## Appendix A. SUPERSEDED: counts under the pre-Amendment-8 scorer")
    w(f"SUPERSEDED. Not a result. Scorer: {PARSER_PATH} at git commit {FROZEN_SCORER_COMMIT} (blob {frozen_blob}), "
      "applied to the same stored transcripts. Kept for transparency only; sections 1 to 7 use the Amendment 9 scorer. "
      "That scorer required the whole transcript to equal the target for names and domain_terms, so carrier "
      "sentences failed. Sample 0.")
    w("### A.1 Pass counts (passes/items) by TTS x recognizer x category")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            cells = []
            for rec in RECOGNIZERS:
                v = [old[(tts, 0, item.id, rec)] for item in by_cat[cat]]
                cells.append(f"{rec} {sum(v)}/{len(v)}")
            w(f"  {tts:10s} {label(cat):52s} " + " | ".join(cells))
    w("### A.2 Attribution counts by TTS x category")
    w("  tts | category | n | TTS-attributed | recognizer-attributed | clean")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            counts = {"tts": 0, "recognizer": 0, "clean": 0}
            for item in by_cat[cat]:
                counts[attributed(tts, 0, item.id, old)] += 1
            w(f"  {tts} | {label(cat)} | {len(by_cat[cat])} | {counts['tts']} | {counts['recognizer']} | {counts['clean']}")
    w("### A.3 Pass totals under each scorer: sample-0 recognizer decodes (seven recognizers x 40 items per cell) that pass")
    w("  tts | category | decodes | superseded pass | Amendment 9 pass")
    for tts in TTS_NAMES:
        for cat in CATEGORIES:
            keys = [(tts, 0, item.id, rec) for item in by_cat[cat] for rec in RECOGNIZERS]
            w(f"  {tts} | {label(cat)} | {len(keys)} | {sum(old[k] for k in keys)} | {sum(pass_[k] for k in keys)}")
    w("")

    text = "\n".join(out) + "\n"
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
