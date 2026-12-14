"""Run the Amendment 7 Harvard sentence TTS admission gate."""

from __future__ import annotations

import gc
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version as package_version

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.systems.local import PiperTTS, WhisperSmallRecognizer
from sfbench.systems.phase1a import Qwen3TTSTTS
from sfbench.git_guard import ensure_clean_git_tree

SEED = 20261213
SENTENCE_PATH = ROOT / "data" / "sanity" / "harvard_lists_1_2.txt"
OUTPUT_PATH = ROOT / "results" / "phase1" / "sanity_gate.txt"
AUDIO_DIR = ROOT / "cache" / "phase1a-sanity"
TTS_FACTORIES = (
    ("Piper en_US-lessac-medium", lambda: PiperTTS(binary=ROOT / ".venv" / "bin" / "piper")),
    ("Qwen3-TTS-12Hz-0.6B-Base", Qwen3TTSTTS),
)


def sentences() -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    current_list = 0
    for raw in SENTENCE_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        match = re.fullmatch(r"List ([12])", line)
        if match:
            current_list = int(match.group(1))
            continue
        match = re.fullmatch(r"(\d+)\. (.+)", line)
        if match:
            result.append((f"list{current_list}-{int(match.group(1)):02d}", match.group(2)))
    if len(result) != 20:
        raise ValueError(f"expected 20 Harvard sentences, found {len(result)}")
    return result


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", text.casefold())


def word_errors(reference: list[str], hypothesis: list[str]) -> int:
    previous = list(range(len(hypothesis) + 1))
    for i, ref_word in enumerate(reference, start=1):
        current = [i]
        for j, hyp_word in enumerate(hypothesis, start=1):
            current.append(min(
                current[-1] + 1,
                previous[j] + 1,
                previous[j - 1] + (ref_word != hyp_word),
            ))
        previous = current
    return previous[-1]


def set_seed() -> None:
    random.seed(SEED)
    try:
        import numpy as np
        import torch
    except ImportError:
        return
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)


def package(name: str) -> str:
    try:
        return package_version(name)
    except PackageNotFoundError:
        return "unavailable"


def source_commit() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
        capture_output=True, text=True,
    ).stdout.strip()


def run() -> int:
    ensure_clean_git_tree(root=ROOT)
    rows = sentences()
    sentence_bytes = SENTENCE_PATH.read_bytes()
    fingerprint = hashlib.sha256(sentence_bytes).hexdigest()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(AUDIO_DIR / "clips", ignore_errors=True)
    (AUDIO_DIR / "clips").mkdir(parents=True)

    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        torch_version = torch.__version__
        cuda_version = torch.version.cuda or "none"
    except ImportError:
        device, torch_version, cuda_version = "unknown", "unavailable", "unavailable"

    systems: list[dict[str, object]] = []
    for system_name, factory in TTS_FACTORIES:
        set_seed()
        instance = factory()
        load_seconds = 0.0
        if hasattr(instance, "load"):
            load_start = time.perf_counter()
            instance.load()
            load_seconds = time.perf_counter() - load_start
        version = str(instance.version)
        tts_rows: list[dict[str, object]] = []
        for item_id, sentence in rows:
            audio_path = AUDIO_DIR / "clips" / f"{system_name.split()[0].lower()}-{item_id}.wav"
            synth_start = time.perf_counter()
            generated: Path | None = None
            error = None
            try:
                generated = Path(instance.synthesize(sentence, "default"))
                shutil.copyfile(generated, audio_path)
                if generated != audio_path and generated.name.startswith(("sfbench-piper-", "sfbench-phase1a-")):
                    generated.unlink(missing_ok=True)
                import soundfile as sf
                info = sf.info(audio_path)
                duration = info.frames / info.samplerate
            except Exception as exc:
                duration = None
                error = f"{type(exc).__name__}: {exc}"
                audio_path.unlink(missing_ok=True)
            synth_seconds = time.perf_counter() - synth_start
            limit = max(3.0, 3 * len(sentence) / 15)
            babble = duration is not None and duration > limit
            tts_rows.append({
                "item_id": item_id, "reference": sentence,
                "audio": str(audio_path.relative_to(ROOT)) if duration is not None else None,
                "duration": duration, "limit": limit, "babble": babble,
                "synth_seconds": synth_seconds, "error": error,
            })
            print(
                f"SYNTH {system_name} {item_id}: {synth_seconds:.3f}s; "
                f"duration={duration if duration is not None else 'ERROR'}; "
                f"babble_limit={limit:.3f}s; babble={babble}; error={error or 'none'}",
                flush=True,
            )
        systems.append({
            "name": system_name, "version": version,
            "load_seconds": load_seconds, "rows": tts_rows,
        })
        del instance
        gc.collect()

    recognizer = WhisperSmallRecognizer()
    recognizer._load()
    recognizer_version = recognizer.version + ";decode:greedy;language:en;timestamps:false"

    for system in systems:
        for row in system["rows"]:  # type: ignore[union-attr]
            reference = str(row["reference"])
            reference_words = tokens(reference)
            transcript = ""
            asr_seconds = 0.0
            if row["error"]:
                transcript = ""
            elif row["babble"]:
                transcript = "[not decoded: babble limit exceeded]"
            else:
                audio_path = ROOT / str(row["audio"])
                max_new_tokens = 3 * len(reference_words) + 10
                asr_start = time.perf_counter()
                transcript = recognizer.transcribe(audio_path, max_new_tokens=max_new_tokens)
                asr_seconds = time.perf_counter() - asr_start
            hyp_words = tokens(transcript) if not transcript.startswith("[") else []
            errors = word_errors(reference_words, hyp_words)
            row["transcript"] = transcript
            row["asr_seconds"] = asr_seconds
            row["reference_words"] = len(reference_words)
            row["word_errors"] = errors
            row["sentence_wer"] = errors / len(reference_words)
            print(
                f"ASR {system['name']} {row['item_id']}: {asr_seconds:.3f}s; "
                f"WER={errors}/{len(reference_words)} ({100 * errors / len(reference_words):.2f}%); "
                f"transcript={transcript!r}",
                flush=True,
            )

    report: list[str] = [
        "Amendment 7 TTS sanity gate",
        f"Item-set fingerprint (SHA256 of data/sanity/harvard_lists_1_2.txt): {fingerprint}",
        f"Git commit: {source_commit()}",
        "Git dirty: " + ("yes" if subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip() else "no"),
        "Systems:",
    ]
    for system in systems:
        report.append(f"  {system['name']}: {system['version']}; load={system['load_seconds']:.3f}s")
    report.extend([
        f"  Frozen recognizer: {recognizer.name}: {recognizer_version}",
        f"Runtime: device={device}; torch={torch_version}; cuda={cuda_version}; transformers={package('transformers')}; piper-tts={package('piper-tts')}; qwen-tts={package('qwen-tts')}",
        f"Seed: {SEED} (Python, NumPy, Torch reset once before each TTS system)",
        f"Timestamp: {datetime.now(timezone.utc).isoformat()}",
        "Command: .venv/bin/python scripts/phase1a_sanity_gate.py",
        "Source: IEEE Recommended Practice for Speech Quality Measurements (1969), Appendix C, Harvard sentences lists 1 and 2; transcription at https://www.cs.columbia.edu/~hgs/audio/harvard.html",
        "Gate: pooled WER <= 10%; no clip duration may exceed max(3 s, 3 * characters / 15). Over-limit audio is not decoded and counts as all reference words deleted.",
        "Whisper decode cap: 3 * normalized reference word count + 10 tokens per sentence.",
        "",
    ])

    gate_failed = False
    for system in systems:
        tts_rows = system["rows"]  # type: ignore[assignment]
        total_errors = sum(int(row["word_errors"]) for row in tts_rows)
        total_words = sum(int(row["reference_words"]) for row in tts_rows)
        pooled_wer = total_errors / total_words if total_words else 1.0
        babble_count = sum(bool(row["babble"]) for row in tts_rows)
        synthesis_times = [float(row["synth_seconds"]) for row in tts_rows]
        passed = pooled_wer <= 0.10 and babble_count == 0 and not any(row["error"] for row in tts_rows)
        gate_failed |= not passed
        report.extend([
            f"## {system['name']}: {'PASS' if passed else 'FAIL'}",
            f"Pooled WER: {total_errors}/{total_words} = {100 * pooled_wer:.2f}%",
            f"Babble clips: {babble_count}/20",
            f"Synthesis seconds per sentence: mean={statistics.mean(synthesis_times):.3f}; min={min(synthesis_times):.3f}; max={max(synthesis_times):.3f}",
            "item_id | reference | clip_s / limit_s | synth_s | WER | transcript",
            "--- | --- | ---: | ---: | ---: | ---",
        ])
        for row in tts_rows:
            duration = "ERROR" if row["duration"] is None else f"{float(row['duration']):.3f} / {float(row['limit']):.3f}"
            wer_text = f"{100 * float(row['sentence_wer']):.2f}% ({row['word_errors']}/{row['reference_words']})"
            transcript = str(row["transcript"]).replace("|", "\\|").replace("\n", " ")
            reference = str(row["reference"]).replace("|", "\\|")
            report.append(f"{row['item_id']} | {reference} | {duration} | {float(row['synth_seconds']):.3f} | {wer_text} | {transcript}")
        report.append("")

    text = "\n".join(report) + "\n"
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(text, encoding="utf-8")
    print("\n" + text, flush=True)
    return 1 if gate_failed else 0


if __name__ == "__main__":
    raise SystemExit(run())
