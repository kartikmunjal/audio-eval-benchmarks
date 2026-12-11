"""Pinned local Wav2Vec2 phoneme recognition."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import numpy as np
import soundfile as sf

from sfbench.systems.manifest import verify_model_files

MODEL_ID = "facebook/wav2vec2-lv-60-espeak-cv-ft"
MODEL_REVISION = "ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = PROJECT_ROOT / "models" / "phoneme-wav2vec2"


def package_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "unavailable"


class Wav2Vec2PhonemeRecognizer:
    name = MODEL_ID

    def __init__(self) -> None:
        self.version = f"revision:{MODEL_REVISION};transformers:{package_version('transformers')}"
        self._processor = None
        self._model = None
        self._torch = None

    def _load(self) -> None:
        if self._model is not None:
            return
        try:
            import torch
            from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
        except ImportError as exc:
            raise RuntimeError("Install the 'systems' extra to use the phoneme recognizer.") from exc
        model_files = sorted(path for path in MODEL_DIR.iterdir() if path.is_file())
        verify_model_files(model_files)
        self._processor = Wav2Vec2Processor.from_pretrained(str(MODEL_DIR), local_files_only=True)
        self._model = Wav2Vec2ForCTC.from_pretrained(str(MODEL_DIR), local_files_only=True).eval()
        self._torch = torch

    def transcribe(self, audio_path: str | Path) -> str:
        self._load()
        audio, sample_rate = sf.read(audio_path, dtype="float32", always_2d=True)
        mono = audio.mean(axis=1)
        if sample_rate != 16_000:
            sample_count = max(1, round(len(mono) * 16_000 / sample_rate))
            old_positions = np.arange(len(mono), dtype=np.float64)
            new_positions = np.linspace(0, max(0, len(mono) - 1), sample_count)
            mono = np.interp(new_positions, old_positions, mono).astype(np.float32)
        inputs = self._processor(mono, sampling_rate=16_000, return_tensors="pt")
        with self._torch.inference_mode():
            logits = self._model(**inputs).logits
        prediction = logits.argmax(dim=-1)
        return self._processor.batch_decode(prediction)[0].strip()
