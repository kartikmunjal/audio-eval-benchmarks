"""Rescore the stored Phase 1 test and natural transcripts with scorer v2 (PREREG Amendment 12). Secondary analysis.

Reads results/raw/phase1_{test,natural}/recognitions.jsonl and audio_manifest.jsonl (stored transcripts; no audio, no
synthesis, no decoding), scores each decode with v1 (Amendment 9, unchanged) and with the tagged scorer v2, and writes
results/phase1/v2_rescore_report.txt. Every v2 number is labelled "secondary, Amendment 12". v1 stays the primary scorer.
The H1 test and the bootstrap are the ones in scripts/phase1_final_report.py section 7 (same seed, same draws).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, Callable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import Item, read_jsonl
from sfbench.normalize import scorer_v2
from sfbench.normalize.parser import score_transcript
from sfbench.phase1 import (
    BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, FAMILIES, HELD_OUT_CATEGORY, PRIMARY_CATEGORIES, PRIMARY_SEED,
    RECOGNIZERS, attribution, family_fails, git_dirty, runtime_line, source_commit,
)

TTS_NAMES = ("piper", "qwen3-tts")
CATEGORIES = PRIMARY_CATEGORIES + (HELD_OUT_CATEGORY,)
TAG = "secondary, Amendment 12"
SPLITS = {
    "test": {"path": ROOT / "data" / "heldout" / "test.jsonl", "run_dir": "phase1_test", "title": "test split",
             "run_commit": "4f2ae84d8f7a949dd833defb89d1c186e1e029d3"},
    "natural": {"path": ROOT / "data" / "heldout" / "natural_final.jsonl", "run_dir": "phase1_natural",
                "title": "final natural split", "run_commit": "4f2ae84d8f7a949dd833defb89d1c186e1e029d3"},
}


def rows_of(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt(successes: int, total: int) -> str:
    return f"{100 * successes / total:.1f}% ({successes}/{total})" if total else "n/a"


def load_split(name: str, spec: dict[str, Any]) -> dict[str, Any]:
    raw = ROOT / "results" / "raw" / spec["run_dir"]
    items = sorted(read_jsonl(spec["path"]), key=lambda item: item.id)
    clips: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows_of(raw / "audio_manifest.jsonl"):
        key = (row["tts"], row["item_id"])
        if row["error"] is None or key not in clips or clips[key]["error"] is not None:
            clips[key] = row
    recs: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows_of(raw / "recognitions.jsonl"):
        key = (row["tts"], row["item_id"], row["recognizer"])
        if row["error"] is None or key not in recs or recs[key]["error"] is not None:
            recs[key] = row
    problems = [f"missing clip {tts} {i.id}" for tts in TTS_NAMES for i in items if (tts, i.id) not in clips]
    for key, row in clips.items():
        if row["error"] is None and not row["babble"]:
            problems += [f"missing recognition {key} {rec}" for rec in RECOGNIZERS if (*key, rec) not in recs]
    if problems:
        raise SystemExit(f"{name}: incomplete stored run ({len(problems)} problems): {problems[:5]}")
    return {"items": items, "clips": clips, "recs": recs, "raw": raw}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "results" / "phase1" / "v2_rescore_report.txt"))
    parser.add_argument("--gate", default=str(ROOT / "results" / "validation" / "scorer_v2_gate.txt"))
    args = parser.parse_args()
    ensure_clean_git_tree(root=ROOT)
    start_commit, start_dirty = source_commit(ROOT), git_dirty(ROOT)
    tag_commit = subprocess.run(["git", "rev-list", "-n", "1", "scorer-v2.0.0"], cwd=ROOT, capture_output=True,
                                text=True).stdout.strip()
    gate_text = Path(args.gate).read_text(encoding="utf-8")
    gate_status: dict[str, bool] = {}
    for cat in ("numbers", "dates_times", "currency", "phone_id_acronym"):
        gate_status[cat] = f"{cat}: valid under v2" in gate_text
    phone_valid = gate_status["phone_id_acronym"]
    h1_categories = PRIMARY_CATEGORIES

    out: list[str] = []
    w = out.append
    w("Phase 1 rescoring with scorer v2 (PREREG Amendment 12). SECONDARY ANALYSIS: v1 is the primary scorer and "
      "its reports (test_report.txt, natural_report.txt) stand unchanged.")
    w(f"Every v2 number below is labelled \"{TAG}\".")
    w(f"Scorer v2: sfbench.normalize.scorer_v2 version {scorer_v2.SCORER_VERSION}, git tag scorer-v2.0.0 = {tag_commit}")
    w(f"Scorer v1: sfbench.normalize.parser.score_transcript (Amendment 9), unchanged")
    w(f"Gate result file: results/validation/scorer_v2_gate.txt sha256 {sha256_file(Path(args.gate))}")
    w("Gate status by category: " + "; ".join(f"{c} {'valid' if ok else 'INVALID'}" for c, ok in gate_status.items()))
    w(f"phone_id_acronym: {'valid under v2 (passed the gate); shown, and included in the labelled six-category H1 variant only' if phone_valid else 'INVALID under v2 (failed the gate): not interpreted, excluded'}")
    w(f"Git commit (report): {start_commit}")
    w("Git dirty at report start: " + ("yes" if start_dirty else "no"))
    w(f"Runtime (report machine): {runtime_line()}")
    w(f"Stored inputs: transcripts and audio manifests of the Phase 1 runs; no synthesis, no decoding, CPU only. "
      f"Systems (as recorded for the runs): piper, qwen3-tts; whisper-small and five B100 adapters; moonshine-base.")
    w(f"Seeds: sample {PRIMARY_SEED} (run); bootstrap {BOOTSTRAP_RESAMPLES} resamples, seed {BOOTSTRAP_SEED}, same "
      "draw order as scripts/phase1_final_report.py section 7.")
    w(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    w("Command: python -X utf8 scripts/phase1_v2_rescore.py")
    w("Families (Amendment 5.3): whisper = whisper-small + five B100 adapters (fails if at least half fail); "
      "moonshine = moonshine-base. Attribution: tts / recognizer / clean as in the Phase 1 reports.")
    w("")

    for split_name, spec in SPLITS.items():
        data = load_split(split_name, spec)
        items, clips, recs, raw = data["items"], data["clips"], data["recs"], data["raw"]
        by_cat = {c: [i for i in items if i.category == c] for c in CATEGORIES}
        synth_errors = {k for k, r in clips.items() if r["error"] is not None}
        babble = {k for k, r in clips.items() if r["error"] is None and r["babble"]}

        def transcript_of(tts: str, item: Item, rec: str) -> str | None:
            if (tts, item.id) in synth_errors or (tts, item.id) in babble:
                return None
            row = recs[(tts, item.id, rec)]
            return None if row["error"] is not None else row["transcript"]

        def build(scorer: Callable[[str, Item], Any]) -> dict[tuple[str, str, str], bool]:
            table = {}
            for tts in TTS_NAMES:
                for item in items:
                    for rec in RECOGNIZERS:
                        text = transcript_of(tts, item, rec)
                        table[(tts, item.id, rec)] = False if text is None else bool(scorer(text, item))
            return table

        tables = {"v1": build(score_transcript), "v2": build(scorer_v2.score_v2)}

        def family_pass(table, tts, item_id, family) -> bool:
            return not family_fails([table[(tts, item_id, rec)] for rec in FAMILIES[family]])

        def attributed(table, tts, item_id) -> str:
            return attribution({fam: not family_pass(table, tts, item_id, fam) for fam in FAMILIES})

        w(f"# {spec['title'].upper()}")
        w(f"Items file: {spec['path'].relative_to(ROOT).as_posix()} sha256 {sha256_file(spec['path'])}; items {len(items)}; "
          + "per category " + "; ".join(f"{c} {len(by_cat[c])}" for c in CATEGORIES))
        w(f"Recognitions: {raw.relative_to(ROOT).as_posix()}/recognitions.jsonl sha256 "
          f"{sha256_file(raw / 'recognitions.jsonl')} ({len(recs)} decodes); audio manifest sha256 "
          f"{sha256_file(raw / 'audio_manifest.jsonl')} ({len(clips)} clips)")
        w(f"Run commit (recorded in the Phase 1 report): {spec['run_commit']}")
        agree = sum(tables["v1"][k] == tables["v2"][k] for k in tables["v1"])
        w(f"Verdicts identical under v1 and v2: {fmt(agree, len(tables['v1']))}; changed v1 FAIL to v2 PASS: "
          f"{sum((not tables['v1'][k]) and tables['v2'][k] for k in tables['v1'])}; changed v1 PASS to v2 FAIL: "
          f"{sum(tables['v1'][k] and not tables['v2'][k] for k in tables['v1'])}")
        w("")

        w(f"## {split_name}.1 Pass rate by TTS x category x recognizer family, v1 beside v2 ({TAG} for the v2 column)")
        w("  tts | category | n | family | v1 | v2 (" + TAG + ")")
        for tts in TTS_NAMES:
            for cat in CATEGORIES:
                n = len(by_cat[cat])
                tag = ""
                if cat == "phone_id_acronym":
                    tag = "" if phone_valid else " [v2 INVALID: not interpreted]"
                for fam in tuple(FAMILIES) + ("all families",):
                    cells = []
                    for ver in ("v1", "v2"):
                        t = tables[ver]
                        if fam == "all families":
                            k = sum(attributed(t, tts, i.id) == "clean" for i in by_cat[cat])
                        else:
                            k = sum(family_pass(t, tts, i.id, fam) for i in by_cat[cat])
                        cells.append(fmt(k, n))
                    if cat == "phone_id_acronym" and not phone_valid:
                        cells[1] = "INVALID"
                    w(f"  {tts} | {cat}{tag} | {n} | {fam} | {cells[0]} | {cells[1]}")
        w("")

        w(f"## {split_name}.2 Attribution counts by TTS x category ({TAG} for v2)")
        w("  tts | category | n | scorer | TTS-attributed | recognizer-attributed | clean")
        for tts in TTS_NAMES:
            for cat in CATEGORIES:
                for ver in ("v1", "v2"):
                    if cat == "phone_id_acronym" and ver == "v2" and not phone_valid:
                        w(f"  {tts} | {cat} | {len(by_cat[cat])} | v2 | INVALID | INVALID | INVALID")
                        continue
                    counts = {"tts": 0, "recognizer": 0, "clean": 0}
                    for i in by_cat[cat]:
                        counts[attributed(tables[ver], tts, i.id)] += 1
                    w(f"  {tts} | {cat} | {len(by_cat[cat])} | {ver} | {counts['tts']} | {counts['recognizer']} | {counts['clean']}")
        w("")

        w(f"## {split_name}.3 H1 primary test, same code and bootstrap as report section 7 ({TAG} for v2)")
        w("Scope: the five primary categories (PREREG H1; phone_id_acronym excluded). Pair unit = failing TTS x recognizer "
          "x item (14 pairs per item), PRIMARY. Not-clean unit = TTS x item with some family failing, SENSITIVITY. "
          "Decision: PASS only if the point estimate exceeds 0.50 and the one-sided bootstrap p (share <= 0.50) is "
          "below 0.05.")

        def h1(scorer_name: str, unit: str, cats: tuple[str, ...]) -> None:
            t = tables[scorer_name]
            rng = np.random.default_rng(BOOTSTRAP_SEED)
            draws = {c: (rng.integers(0, len(by_cat[c]), size=(BOOTSTRAP_RESAMPLES, len(by_cat[c])))
                         if by_cat[c] else None) for c in cats}
            if unit == "pair":
                fails = {c: np.array([sum(not t[(tts, i.id, rec)] for tts in TTS_NAMES for rec in RECOGNIZERS)
                                      for i in by_cat[c]]) for c in cats}
            else:
                fails = {c: np.array([sum(attributed(t, tts, i.id) != "clean" for tts in TTS_NAMES)
                                      for i in by_cat[c]]) for c in cats}
            totals = np.array([fails[c].sum() for c in cats], dtype=float)
            order = sorted(range(len(cats)), key=lambda k: (-totals[k], cats[k]))
            share = totals[order[:2]].sum() / totals.sum() if totals.sum() else float("nan")
            boot = np.zeros((BOOTSTRAP_RESAMPLES, len(cats)))
            for k, c in enumerate(cats):
                if draws[c] is not None:
                    boot[:, k] = fails[c][draws[c]].sum(axis=1)
            denom = boot.sum(axis=1)
            top2 = np.sort(boot, axis=1)[:, -2:].sum(axis=1)
            shares = np.where(denom > 0, top2 / np.where(denom > 0, denom, 1), np.nan)
            lo, hi = np.nanpercentile(shares, [2.5, 97.5])
            p_one = float(np.nanmean(shares <= 0.5))
            verdict = "PASS" if (share > 0.5 and p_one < 0.05) else "FAIL"
            label = f"{scorer_name} ({'primary scorer' if scorer_name == 'v1' else TAG})"
            w(f"  [{label}] unit {unit}: failures per category: " + "; ".join(
                f"{c} {int(totals[k])}" for k, c in enumerate(cats)))
            w(f"  [{label}] unit {unit}: two worst categories {cats[order[0]]}, {cats[order[1]]}; share "
              f"{share:.4f} ({int(totals[order[:2]].sum())}/{int(totals.sum())}); 95% CI [{lo:.4f}, {hi:.4f}]; "
              f"one-sided bootstrap p = {p_one:.4f}; point estimate > 0.50: {'yes' if share > 0.5 else 'no'}; "
              f"H1 primary test: {verdict}")

        for unit, name in (("pair", "PRIMARY unit"), ("not-clean", "SENSITIVITY unit")):
            w(f"### {split_name}.3 {name} ({unit})")
            for ver in ("v1", "v2"):
                h1(ver, unit, h1_categories)
        if phone_valid:
            w(f"### {split_name}.3 extra, labelled: six categories including phone_id_acronym (valid under v2 only; "
              f"{TAG}; not the preregistered scope)")
            for unit in ("pair", "not-clean"):
                h1("v2", unit, CATEGORIES)
        w("")

    text = "\n".join(out) + "\n"
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
