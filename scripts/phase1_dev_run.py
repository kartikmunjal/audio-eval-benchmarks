"""Phase 1 stage B, dev split only: synthesize and recognize every dev item (PREREG Amendments 5 and 7).

For Piper and Qwen3-TTS, every dev item is synthesized three times (seeds 20261213, 20261214,
20261215; sample index 0 is the primary analysis). Clips longer than the babble limit are not
decoded. Every other clip goes through all seven recognizers (whisper-small, five B100 adapters,
moonshine-base) with greedy decoding, English, and the decode cap. Raw outputs are appended to
results/raw/<run-dir>/ (git-ignored) as each item finishes, so a crash loses at most one item and a
restart skips finished work. Audio stays under cache/ (git-ignored) with a sha256 manifest.
Scoring and statistics are done by scripts/phase1_dev_report.py, not here. Never reads data/heldout/.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gc
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import Item, read_jsonl
from sfbench.phase1 import (
    PRIMARY_SEED, SAMPLE_SEEDS, B100_MEMBERS, decode_cap, git_dirty, is_babble, babble_limit_seconds,
    piper_binary, runtime_line, source_commit,
)
from sfbench.systems.local import PiperTTS, WhisperSmallRecognizer
from sfbench.systems.phase1a import B100WhisperRecognizer, MoonshineRecognizer, Qwen3TTSTTS

DEV_PATH = ROOT / "data" / "items" / "dev.jsonl"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def read_rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    # A torn final line from a crash mid-write; the item is simply not finished.
                    print(f"WARNING: ignoring unparsable line in {path.name}", flush=True)
    return rows


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def free_gpu() -> None:
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


def synth_phase(items: list[Item], manifest: Path, audio_root: Path, events: Path,
                seeds: tuple[int, ...] = SAMPLE_SEEDS) -> None:
    import soundfile as sf

    done = {(r["tts"], r["sample"], r["item_id"]) for r in read_rows(manifest)
            if r.get("error") is None and (ROOT / r["path"]).is_file()}
    factories: list[tuple[str, Callable[[], Any]]] = [
        ("piper", lambda: PiperTTS(binary=piper_binary(ROOT))),
        ("qwen3-tts", Qwen3TTSTTS),
    ]
    for tts_name, factory in factories:
        pending = [(k, seed, item) for k, seed in enumerate(seeds) for item in items
                   if (tts_name, k, item.id) not in done]
        print(f"TTS {tts_name}: {len(pending)} of {len(seeds) * len(items)} clips to synthesize", flush=True)
        if not pending:
            continue
        instance = factory()
        load_seconds = 0.0
        if hasattr(instance, "load"):
            start = time.perf_counter()
            instance.load()
            load_seconds = time.perf_counter() - start
        append_jsonl(events, {"event": "tts_loaded", "utc": utc_now(), "tts": tts_name,
                              "version": str(instance.version), "load_seconds": load_seconds})
        phase_start = time.perf_counter()
        for count, (k, seed, item) in enumerate(pending, start=1):
            destination = audio_root / tts_name / f"s{k}" / f"{item.id}.wav"
            destination.parent.mkdir(parents=True, exist_ok=True)
            row: dict[str, Any] = {
                "tts": tts_name, "sample": k, "item_id": item.id, "category": item.category,
                "seed": seed if tts_name == "qwen3-tts" else None,
                "seeded": tts_name == "qwen3-tts", "utc": utc_now(),
            }
            start = time.perf_counter()
            try:
                if tts_name == "qwen3-tts":
                    generated = Path(instance.synthesize(item.written, "default", seed=seed))
                else:
                    generated = Path(instance.synthesize(item.written, "default"))
                seconds = time.perf_counter() - start
                shutil.copyfile(generated, destination)
                if generated != destination:
                    generated.unlink(missing_ok=True)
                info = sf.info(destination)
                duration = info.frames / info.samplerate
                row.update({
                    "path": destination.relative_to(ROOT).as_posix(), "sha256": sha256_file(destination),
                    "duration": duration, "limit": babble_limit_seconds(item.written),
                    "babble": is_babble(duration, item.written), "synth_seconds": seconds, "error": None,
                })
                if tts_name == "qwen3-tts":  # Amendment 10.4 stop record
                    row["qwen_stop"] = dict(getattr(instance, "last_synth", {}) or {})
            except Exception as exc:  # recorded, never silently skipped
                destination.unlink(missing_ok=True)
                row.update({"path": None, "sha256": None, "duration": None, "limit": babble_limit_seconds(item.written),
                            "babble": None, "synth_seconds": time.perf_counter() - start,
                            "error": f"{type(exc).__name__}: {exc}"})
            append_jsonl(manifest, row)
            if count % 20 == 0 or count == len(pending) or row["error"]:
                print(f"  {tts_name} {count}/{len(pending)} {item.id} s{k} "
                      f"{'ERROR ' + row['error'] if row['error'] else 'ok'}", flush=True)
        append_jsonl(events, {"event": "phase_end", "phase": f"synth-{tts_name}", "utc": utc_now(),
                              "seconds": time.perf_counter() - phase_start, "clips": len(pending)})
        del instance
        free_gpu()


def asr_phase(items: list[Item], manifest: Path, results: Path, events: Path) -> None:
    by_id = {item.id: item for item in items}
    clips = {}
    for row in read_rows(manifest):
        if row.get("error") is None and (ROOT / row["path"]).is_file():
            clips[(row["tts"], row["sample"], row["item_id"])] = row
    decodable = sorted(key for key, row in clips.items() if not row["babble"])
    print(f"ASR: {len(clips)} clips, {len(decodable)} not babble", flush=True)
    finished = {(r["tts"], r["sample"], r["item_id"], r["recognizer"]) for r in read_rows(results)
                if r.get("error") is None}
    recognizers: list[tuple[str, Callable[[], Any]]] = [("whisper-small", WhisperSmallRecognizer)]
    recognizers += [(f"whisper-b100-seed-{seed}", (lambda seed=seed: B100WhisperRecognizer(seed)))
                    for seed in (11, 22, 33, 44, 55)]
    recognizers.append(("moonshine-base", MoonshineRecognizer))
    assert tuple(name for name, _ in recognizers[1:6]) == B100_MEMBERS
    for name, factory in recognizers:
        pending = [key for key in decodable if (*key, name) not in finished]
        print(f"ASR {name}: {len(pending)} of {len(decodable)} clips to decode", flush=True)
        if not pending:
            continue
        instance = factory()
        start = time.perf_counter()
        instance.load() if hasattr(instance, "load") else instance._load()
        load_seconds = time.perf_counter() - start
        append_jsonl(events, {"event": "recognizer_loaded", "utc": utc_now(), "recognizer": name,
                              "version": str(instance.version) + ";decode:greedy;language:en;timestamps:false",
                              "load_seconds": load_seconds})
        phase_start = time.perf_counter()
        for count, key in enumerate(pending, start=1):
            tts_name, k, item_id = key
            item = by_id[item_id]
            cap = decode_cap(item.written)
            row = {"tts": tts_name, "sample": k, "item_id": item_id, "recognizer": name,
                   "max_new_tokens": cap, "utc": utc_now()}
            start = time.perf_counter()
            try:
                transcript = instance.transcribe(ROOT / clips[key]["path"], max_new_tokens=cap)
                decode = getattr(instance, "last_decode", {}) or {}
                row.update({"transcript": transcript, "hit_cap": decode.get("hit_cap"),
                            "generated_len": decode.get("generated_len"),
                            "asr_seconds": time.perf_counter() - start, "error": None})
            except Exception as exc:
                row.update({"transcript": None, "hit_cap": None, "generated_len": None,
                            "asr_seconds": time.perf_counter() - start, "error": f"{type(exc).__name__}: {exc}"})
            append_jsonl(results, row)
            if count % 100 == 0 or count == len(pending) or row["error"]:
                print(f"  {name} {count}/{len(pending)} {tts_name} s{k} {item_id} "
                      f"{'ERROR ' + row['error'] if row['error'] else 'ok'}", flush=True)
        append_jsonl(events, {"event": "phase_end", "phase": f"asr-{name}", "utc": utc_now(),
                              "seconds": time.perf_counter() - phase_start, "clips": len(pending)})
        del instance
        free_gpu()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", default="phase1_dev", help="name under results/raw and cache (use another name for a dry run)")
    parser.add_argument("--limit", type=int, default=None, help="dry run: only the first N dev items per category (not a result)")
    parser.add_argument("--phase", choices=("all", "synth", "asr"), default="all")
    parser.add_argument("--accept-new-commit", action="store_true",
                        help="continue a run that was started on a different commit (recorded in events)")
    args = parser.parse_args()
    ensure_clean_git_tree(root=ROOT)
    commit = source_commit(ROOT)

    raw = ROOT / "results" / "raw" / args.run_dir
    audio_root = ROOT / "cache" / args.run_dir / "audio"
    manifest, results, events = raw / "audio_manifest.jsonl", raw / "recognitions.jsonl", raw / "events.jsonl"
    previous = {r["commit"] for r in read_rows(events) if r.get("event") == "run_start"}
    if previous and commit not in previous and not args.accept_new_commit:
        print(f"Refusing to continue: earlier work used commit(s) {sorted(previous)}, now {commit}. "
              "Pass --accept-new-commit to mix them (recorded in events).", file=sys.stderr)
        return 2

    items = sorted(read_jsonl(DEV_PATH), key=lambda item: item.id)
    if args.limit is not None:
        seen: dict[str, int] = {}
        kept = []
        for item in items:
            seen[item.category] = seen.get(item.category, 0) + 1
            if seen[item.category] <= args.limit:
                kept.append(item)
        items = kept
    if any(item.split != "dev" for item in items):
        raise SystemExit("non-dev item found in dev items file")
    append_jsonl(events, {
        "event": "run_start", "utc": utc_now(), "commit": commit, "dirty": git_dirty(ROOT),
        "runtime": runtime_line(), "items": len(items), "limit": args.limit, "phase": args.phase,
        "dev_sha256": sha256_file(DEV_PATH), "primary_seed": PRIMARY_SEED, "seeds": list(SAMPLE_SEEDS),
    })
    wall = time.perf_counter()
    if args.phase in ("all", "synth"):
        synth_phase(items, manifest, audio_root, events)
    if args.phase in ("all", "asr"):
        asr_phase(items, manifest, results, events)
    append_jsonl(events, {"event": "run_end", "utc": utc_now(), "seconds": time.perf_counter() - wall})
    print(f"Done in {time.perf_counter() - wall:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
