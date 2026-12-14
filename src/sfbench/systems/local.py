"""Local Piper synthesis and locally cached Hugging Face Whisper inference."""

from __future__ import annotations

import hashlib
from importlib.metadata import PackageNotFoundError, version as package_version
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Mapping

from .manifest import listed_model_files, verify_model_files

WHISPER_MODEL = "openai/whisper-small"
WHISPER_REVISION = "97ff8e2b962f6284bb3254c54a7bb6c03379f54f"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _model_fingerprint(path: Path) -> str:
    model_hash = _sha256(path) if path.is_file() else "unavailable"
    config_path = Path(str(path) + ".json")
    config_hash = _sha256(config_path) if config_path.is_file() else "no-sidecar"
    return f"{model_hash}/{config_hash}"


def whisper_hit_cap(decode: dict, max_new_tokens: int | None) -> bool | None:
    """Whisper generate() returns only newly generated tokens, without a trailing end-of-text
    token, so a decode hit the cap when the new-token count reaches max_new_tokens."""
    length = decode.get("generated_len")
    if max_new_tokens is None or length is None:
        return None
    return length >= max_new_tokens


def track_generate(model) -> dict:
    """Wrap model.generate to record whether decoding ended with an end-of-text token.

    The returned dict is updated on every call: generated_len (sequence length returned
    by generate) and ended_with_eos. A decode that stops at max_new_tokens does not end
    with an end-of-text token, which is how decode-cap truncation is detected.
    """
    state: dict = {"generated_len": None, "ended_with_eos": None}
    eos = model.generation_config.eos_token_id
    eos_ids = set(eos) if isinstance(eos, (list, tuple)) else {eos}
    original = model.generate

    def wrapped(*args, **kwargs):
        output = original(*args, **kwargs)
        sequences = output if hasattr(output, "shape") else getattr(output, "sequences", None)
        if sequences is not None:
            state["generated_len"] = int(sequences.shape[-1])
            state["ended_with_eos"] = int(sequences[0, -1]) in eos_ids
        return output

    model.generate = wrapped
    return state


class PiperTTS:
    """Local Piper command-line TTS. Configure a downloaded voice model."""

    name = "Piper"

    def __init__(
        self,
        model_path: str | Path | None = None,
        *,
        binary: str | Path | None = None,
        voice_models: Mapping[str, str | Path] | None = None,
    ) -> None:
        bundled_voice = Path("models/piper/en_US-lessac-medium.onnx")
        configured_model = model_path or os.environ.get("PIPER_MODEL") or (bundled_voice if bundled_voice.is_file() else None)
        if not configured_model:
            raise RuntimeError("Set PIPER_MODEL to a local Piper .onnx voice model before running smoke.")
        self.model_path = Path(configured_model).expanduser()
        self.voice_models = {key: Path(value).expanduser() for key, value in (voice_models or {}).items()}
        model_assets = [self.model_path, Path(str(self.model_path) + ".json")]
        for model in self.voice_models.values():
            model_assets.extend([model, Path(str(model) + ".json")])
        verify_model_files(model_assets)
        self.binary = str(binary or os.environ.get("PIPER_BIN") or shutil.which("piper") or "piper")
        try:
            version_result = subprocess.run([self.binary, "--version"], check=False, capture_output=True,
                                            text=True, timeout=5)
            command_version = (version_result.stdout + " " + version_result.stderr).strip() or "unknown"
        except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
            command_version = "unknown"
        voices = {"default": _model_fingerprint(self.model_path)}
        voices.update({name: _model_fingerprint(path) for name, path in self.voice_models.items()})
        voice_manifest = ",".join(f"{name}={fingerprint}" for name, fingerprint in sorted(voices.items()))
        self.version = f"piper:{command_version};voices:{voice_manifest}"

    def synthesize(self, text: str, voice: str) -> Path:
        model = self.voice_models.get(voice, self.model_path)
        if not model.is_file():
            raise FileNotFoundError(f"Piper voice model does not exist: {model}")
        handle, output_name = tempfile.mkstemp(prefix="sfbench-piper-", suffix=".wav")
        os.close(handle)
        output = Path(output_name)
        command = [self.binary, "--model", str(model), "--output_file", str(output)]
        if voice.isdigit():
            command.extend(["--speaker", voice])
        try:
            subprocess.run(command, input=text, text=True, encoding="utf-8", errors="replace",
                           check=True, capture_output=True)
        except FileNotFoundError as exc:
            output.unlink(missing_ok=True)
            raise RuntimeError(f"Piper executable {self.binary!r} was not found.") from exc
        except subprocess.CalledProcessError as exc:
            output.unlink(missing_ok=True)
            message = exc.stderr.strip() or exc.stdout.strip() or str(exc)
            raise RuntimeError(f"Piper synthesis failed: {message}") from exc
        if not output.is_file() or output.stat().st_size == 0:
            output.unlink(missing_ok=True)
            raise RuntimeError("Piper returned without creating an audio file.")
        return output


class WhisperSmallRecognizer:
    """Transformers Whisper-small at a pinned revision, loaded from verified local files."""

    name = WHISPER_MODEL
    def __init__(self) -> None:
        self._pipeline = None
        self._gen_state: dict = {}
        self.last_decode: dict = {}
        try:
            transformers_version = package_version("transformers")
        except PackageNotFoundError:
            transformers_version = "unavailable"
        self.version = f"revision:{WHISPER_REVISION};transformers:{transformers_version}"

    def _load(self):
        if self._pipeline is not None:
            return self._pipeline
        try:
            import torch
            from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline
        except ImportError as exc:
            raise RuntimeError("Install the 'systems' extra to use local Whisper: uv sync --extra systems --extra dev.") from exc
        model_dir = Path("models/whisper-small")
        model_files = listed_model_files(model_dir)
        verify_model_files(model_files)
        processor = AutoProcessor.from_pretrained(
            str(model_dir), local_files_only=True,
        )
        model = AutoModelForSpeechSeq2Seq.from_pretrained(
            str(model_dir), local_files_only=True,
            torch_dtype=torch.float32,
        )
        device = 0 if torch.cuda.is_available() else -1
        self._gen_state = track_generate(model)
        self._pipeline = pipeline(
            "automatic-speech-recognition", model=model,
            tokenizer=processor.tokenizer,
            feature_extractor=processor.feature_extractor,
            device=device,
        )
        return self._pipeline

    def transcribe(self, audio_path: str | Path, *, max_new_tokens: int | None = None,
                   num_beams: int | None = None) -> str:
        try:
            import numpy as np
            import soundfile as sf
        except ImportError as exc:
            raise RuntimeError("Install the 'systems' extra to load local audio: pip install -e '.[systems]'.") from exc
        audio, sample_rate = sf.read(audio_path, dtype="float32", always_2d=True)
        mono = audio.mean(axis=1)
        if sample_rate != 16_000:
            sample_count = max(1, round(len(mono) * 16_000 / sample_rate))
            old_positions = np.arange(len(mono), dtype=np.float64)
            new_positions = np.linspace(0, max(0, len(mono) - 1), sample_count)
            mono = np.interp(new_positions, old_positions, mono).astype(np.float32)
        generate_kwargs = {"task": "transcribe"}
        if max_new_tokens is not None:
            generate_kwargs["max_new_tokens"] = max_new_tokens
        if num_beams is not None:
            generate_kwargs["num_beams"] = num_beams
        generate_kwargs["language"] = "en"
        result = self._load()(
            {"array": mono, "sampling_rate": 16_000},
            generate_kwargs=generate_kwargs,
            return_timestamps=False,
        )
        self.last_decode = dict(self._gen_state)
        self.last_decode["hit_cap"] = whisper_hit_cap(self.last_decode, max_new_tokens)
        return str(result["text"]).strip()
