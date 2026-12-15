"""Phase 1 stage B for the test split or the final natural split (PREREG Amendments 5, 7, 9 and 10).

Each split is run once: sample 0 only, seed 20261213, both TTS systems, all seven recognizers, the same
voices, decoding and decode cap as the dev run, with the Amendment 10.4 stop added to Qwen3-TTS synthesis.
Reads exactly one file under data/heldout/ (the split's own file), and checks its sha256 first.
Raw outputs go to results/raw/<run-dir>/ (git-ignored); the run resumes after a crash. Scoring is done by
scripts/phase1_final_report.py, not here.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import phase1_dev_run as stage_b
from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import read_jsonl
from sfbench.phase1 import PRIMARY_SEED, git_dirty, runtime_line, source_commit

SPLITS = {
    "test": {"path": ROOT / "data" / "heldout" / "test.jsonl", "split": "test", "run_dir": "phase1_test",
             "sha256": None},
    "natural": {"path": ROOT / "data" / "heldout" / "natural_final.jsonl", "split": "natural",
                "run_dir": "phase1_natural",
                "sha256": "4794fec601a5680d1f79f3e2757d9d037a47bc4fbfa3568df94e8294156b2fee"},
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=sorted(SPLITS), required=True)
    parser.add_argument("--accept-new-commit", action="store_true")
    args = parser.parse_args()
    spec = SPLITS[args.split]
    ensure_clean_git_tree(root=ROOT)
    commit = source_commit(ROOT)

    actual = stage_b.sha256_file(spec["path"])
    if spec["sha256"] is not None and actual != spec["sha256"]:
        print(f"Refusing to run: {spec['path'].name} sha256 {actual} does not match {spec['sha256']}.", file=sys.stderr)
        return 3

    raw = ROOT / "results" / "raw" / spec["run_dir"]
    audio_root = ROOT / "cache" / spec["run_dir"] / "audio"
    manifest, results, events = raw / "audio_manifest.jsonl", raw / "recognitions.jsonl", raw / "events.jsonl"
    previous = {r["commit"] for r in stage_b.read_rows(events) if r.get("event") == "run_start"}
    if previous and commit not in previous and not args.accept_new_commit:
        print(f"Refusing to continue: earlier work used commit(s) {sorted(previous)}, now {commit}.", file=sys.stderr)
        return 2

    items = sorted(read_jsonl(spec["path"]), key=lambda item: item.id)
    if any(item.split != spec["split"] for item in items):
        raise SystemExit(f"item with split other than {spec['split']!r} in {spec['path'].name}")
    stage_b.append_jsonl(events, {
        "event": "run_start", "utc": stage_b.utc_now(), "commit": commit, "dirty": git_dirty(ROOT),
        "runtime": runtime_line(), "items": len(items), "limit": None, "phase": "all", "split": args.split,
        "items_file": spec["path"].relative_to(ROOT).as_posix(), "items_sha256": actual,
        "primary_seed": PRIMARY_SEED, "seeds": [PRIMARY_SEED],
    })
    wall = time.perf_counter()
    stage_b.synth_phase(items, manifest, audio_root, events, seeds=(PRIMARY_SEED,))
    stage_b.asr_phase(items, manifest, results, events)
    stage_b.append_jsonl(events, {"event": "run_end", "utc": stage_b.utc_now(),
                                  "seconds": time.perf_counter() - wall})
    print(f"Done in {time.perf_counter() - wall:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
