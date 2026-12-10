"""Ten-item local TTS-to-ASR smoke run over dev items only."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sfbench.items.schema import Item, read_jsonl
from sfbench.normalize.parser import score_transcript
from .cache import CachedRecognizer, CachedTextToSpeech
from .local import PiperTTS, WhisperSmallRecognizer, WHISPER_MODEL, WHISPER_REVISION

TRAINED_CATEGORIES = ("names", "domain_terms", "numbers", "dates_times", "currency")


def smoke_items(dev_path: str | Path = "data/items/dev.jsonl") -> list[Item]:
    """Select two stable dev items per trained category, never loading heldout."""
    dev_items = read_jsonl(dev_path)
    selected: list[Item] = []
    for category in TRAINED_CATEGORIES:
        category_items = sorted((item for item in dev_items if item.category == category), key=lambda item: item.id)
        if len(category_items) < 2:
            raise ValueError(f"smoke requires at least two dev items in {category}")
        selected.extend(category_items[:2])
    return selected


def run_smoke(
    dev_path: str | Path = "data/items/dev.jsonl",
    *,
    voice: str = "default",
    tts: Any | None = None,
    recognizer: Any | None = None,
) -> list[dict[str, str]]:
    items = smoke_items(dev_path)
    tts_error = None
    asr_error = None
    try:
        tts = CachedTextToSpeech(tts or PiperTTS())
    except Exception as exc:
        tts_error = f"{type(exc).__name__}: {exc}"
        tts = None
    try:
        recognizer = CachedRecognizer(recognizer or WhisperSmallRecognizer())
    except Exception as exc:
        asr_error = f"{type(exc).__name__}: {exc}"
        recognizer = None

    tts_name = tts.name if tts else "Piper"
    tts_version = tts.version if tts else "unavailable"
    asr_name = recognizer.name if recognizer else WHISPER_MODEL
    asr_version = recognizer.version if recognizer else WHISPER_REVISION

    rows: list[dict[str, str]] = []
    for item in items:
        if tts_error or asr_error:
            errors = "; ".join(error for error in (tts_error, asr_error) if error)
            rows.append({"item_id": item.id, "category": item.category, "transcript": "",
                         "tts_name": tts_name, "tts_version": tts_version,
                         "asr_name": asr_name, "asr_version": asr_version,
                         "score": f"BLOCKED: {errors}"})
            continue
        try:
            audio = tts.synthesize(item.written, voice)
            transcript = recognizer.transcribe(audio)
            score = "PASS" if score_transcript(transcript, item) else "FAIL"
            rows.append({"item_id": item.id, "category": item.category,
                         "transcript": transcript, "tts_name": tts_name, "tts_version": tts_version,
                         "asr_name": asr_name, "asr_version": asr_version, "score": score})
        except Exception as exc:
            rows.append({"item_id": item.id, "category": item.category, "transcript": "",
                         "tts_name": tts_name, "tts_version": tts_version,
                         "asr_name": asr_name, "asr_version": asr_version,
                         "score": f"BLOCKED: {type(exc).__name__}: {exc}"})
    return rows
