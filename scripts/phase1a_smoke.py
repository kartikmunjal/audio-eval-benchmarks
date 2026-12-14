"""Timed Stage A smoke run for the open Phase 1a systems."""

from __future__ import annotations

import gc
import argparse
from pathlib import Path
import shutil
import statistics
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.items.schema import Item, read_jsonl
from sfbench.systems.local import PiperTTS, WhisperSmallRecognizer
from sfbench.systems.phase1a import (
    B100WhisperRecognizer,
    MoonshineRecognizer,
    Qwen3TTSTTS,
)

DEV_PATH = ROOT / "data" / "items" / "dev.jsonl"
SMOKE_DIR = ROOT / "cache" / "phase1a-smoke"
SAMPLE_CATEGORIES = ("names", "domain_terms", "numbers", "dates_times", "currency")
PLANNED_TEST_ITEMS = 360  # 60 per category per PREREG's six categories.
PIPER_BIN = ROOT / ".venv" / ("Scripts" if sys.platform == "win32" else "bin") / ("piper.exe" if sys.platform == "win32" else "piper")
TTS_SPEECH_SYSTEMS = (
    ("piper", lambda: PiperTTS(binary=PIPER_BIN)),
    ("qwen3-tts", Qwen3TTSTTS),
)
ASR_SYSTEMS = (
    ("whisper-small", WhisperSmallRecognizer),
    ("whisper-b100-seed-11", lambda: B100WhisperRecognizer(11)),
    ("whisper-b100-seed-22", lambda: B100WhisperRecognizer(22)),
    ("whisper-b100-seed-33", lambda: B100WhisperRecognizer(33)),
    ("whisper-b100-seed-44", lambda: B100WhisperRecognizer(44)),
    ("whisper-b100-seed-55", lambda: B100WhisperRecognizer(55)),
    ("moonshine-base", MoonshineRecognizer),
)


def select_items() -> list[Item]:
    items = read_jsonl(DEV_PATH)
    selected: list[Item] = []
    for category in SAMPLE_CATEGORIES:
        candidates = sorted((item for item in items if item.category == category), key=lambda item: item.id)
        if not candidates:
            raise ValueError(f"No dev smoke item for category {category}")
        selected.append(candidates[0])
    return selected


def _load(system: Any) -> None:
    if isinstance(system, WhisperSmallRecognizer):
        system._load()
    elif hasattr(system, "load"):
        system.load()


def run(*, allow_dirty: bool = False) -> int:
    from sfbench.git_guard import ensure_clean_git_tree

    ensure_clean_git_tree(root=ROOT, allow_dirty=allow_dirty, smoke=True)
    items = select_items()
    dev_count = len(read_jsonl(DEV_PATH))
    print(f"Smoke items: {len(items)} of {dev_count} dev items")
    for item in items:
        print(f"SAMPLE {item.id} [{item.category}] {item.written}")
    print("Planned test split size for estimates: 360 (60 per category; not read)")

    audio_paths: dict[str, dict[str, Path]] = {}
    tts_timings: dict[str, dict[str, Any]] = {}
    failures: list[str] = []
    for name, factory in TTS_SPEECH_SYSTEMS:
        print(f"\nTTS {name}", flush=True)
        instance = factory()
        load_seconds = 0.0
        if name != "piper":
            start = time.perf_counter()
            try:
                instance.load()
            except Exception as exc:
                failures.append(f"{name} load: {type(exc).__name__}: {exc}")
                print(f"BLOCKED load: {type(exc).__name__}: {exc}", flush=True)
                del instance
                gc.collect()
                continue
            load_seconds = time.perf_counter() - start
        print(f"load_seconds={load_seconds:.3f}; version={instance.version}", flush=True)
        audio_paths[name] = {}
        durations: list[float] = []
        output_dir = SMOKE_DIR / name
        output_dir.mkdir(parents=True, exist_ok=True)
        for item in items:
            start = time.perf_counter()
            try:
                generated = Path(instance.synthesize(item.written, "default"))
                elapsed = time.perf_counter() - start
                destination = output_dir / f"{item.id}.wav"
                shutil.copyfile(generated, destination)
                if generated != destination and generated.name.startswith(("sfbench-piper-", "sfbench-phase1a-")):
                    generated.unlink(missing_ok=True)
                audio_paths[name][item.id] = destination
                durations.append(elapsed)
                print(f"SYNTH {item.id} seconds={elapsed:.3f} audio={destination}", flush=True)
            except Exception as exc:
                failures.append(f"{name} synth {item.id}: {type(exc).__name__}: {exc}")
                print(f"SYNTH BLOCKED {item.id}: {type(exc).__name__}: {exc}", flush=True)
        tts_timings[name] = {"load": load_seconds, "items": durations}
        del instance
        gc.collect()

    recognition_timings: dict[str, dict[str, Any]] = {}
    for name, factory in ASR_SYSTEMS:
        print(f"\nASR {name}", flush=True)
        instance = factory()
        start = time.perf_counter()
        try:
            _load(instance)
        except Exception as exc:
            failures.append(f"{name} load: {type(exc).__name__}: {exc}")
            print(f"BLOCKED load: {type(exc).__name__}: {exc}", flush=True)
            del instance
            gc.collect()
            continue
        load_seconds = time.perf_counter() - start
        print(f"load_seconds={load_seconds:.3f}; version={instance.version}", flush=True)
        durations: list[float] = []
        for tts_name, per_tts in audio_paths.items():
            for item in items:
                audio = per_tts.get(item.id)
                if audio is None:
                    continue
                start = time.perf_counter()
                try:
                    transcript = instance.transcribe(audio)
                    elapsed = time.perf_counter() - start
                    durations.append(elapsed)
                    print(
                        f"ASR_RESULT tts={tts_name} item={item.id} seconds={elapsed:.3f} "
                        f"transcript={transcript!r}",
                        flush=True,
                    )
                except Exception as exc:
                    failures.append(f"{name} transcribe {tts_name}/{item.id}: {type(exc).__name__}: {exc}")
                    print(f"ASR BLOCKED tts={tts_name} item={item.id}: {type(exc).__name__}: {exc}", flush=True)
        recognition_timings[name] = {"load": load_seconds, "items": durations}
        del instance
        gc.collect()

    print("\nCPU-time extrapolation from smoke per-item means (rough)")
    for split_name, count in (("dev", dev_count), ("test", PLANNED_TEST_ITEMS)):
        total = 0.0
        complete = True
        for name, timing in tts_timings.items():
            samples = timing["items"]
            if len(samples) != len(items):
                complete = False
                continue
            total += timing["load"] + statistics.mean(samples) * count
        audio_count = count * len(TTS_SPEECH_SYSTEMS)
        for timing in recognition_timings.values():
            samples = timing["items"]
            expected_smoke_asr = len(items) * len(audio_paths)
            if len(samples) != expected_smoke_asr:
                complete = False
                continue
            total += timing["load"] + statistics.mean(samples) * audio_count
        suffix = "" if complete else " (partial: one or more systems/items blocked)"
        print(f"{split_name}: {total / 3600:.2f} CPU hours{suffix}")

    if failures:
        print("\nSmoke failures:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-dirty", action="store_true", help="run this smoke on a dirty tree; output is not an official result")
    raise SystemExit(run(allow_dirty=parser.parse_args().allow_dirty))
