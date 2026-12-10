"""Explicit placeholders for systems whose terms and adapters are not cleared."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping


_TERMS_MESSAGE = "Terms of service must be checked before implementing or calling this adapter."


class DeepgramTTS:
    name = "Deepgram TTS"
    version = "unimplemented"

    def synthesize(self, text: str, voice: str) -> Path:
        raise NotImplementedError(_TERMS_MESSAGE)


class DeepgramSTT:
    name = "Deepgram STT"
    version = "unimplemented"

    def transcribe(self, audio_path: str | Path) -> str:
        raise NotImplementedError(_TERMS_MESSAGE)


class ElevenLabsTTS:
    name = "ElevenLabs TTS"
    version = "unimplemented"

    def synthesize(self, text: str, voice: str) -> Path:
        raise NotImplementedError(_TERMS_MESSAGE)


class ElevenLabsSTT:
    name = "ElevenLabs STT"
    version = "unimplemented"

    def transcribe(self, audio_path: str | Path) -> str:
        raise NotImplementedError(_TERMS_MESSAGE)


class EdgeTTS:
    name = "Microsoft Edge TTS"
    version = "unimplemented"

    def synthesize(self, text: str, voice: str) -> Path:
        raise NotImplementedError(_TERMS_MESSAGE)


class AdaptedWhisperRecognizer:
    """Future adapter for an externally adapted Whisper checkpoint."""

    name = "adapted Whisper"
    version = "checkpoint-configured-unimplemented"

    def __init__(self, config: Mapping[str, object]) -> None:
        checkpoint = config.get("checkpoint_path")
        if not isinstance(checkpoint, str) or not checkpoint.strip():
            raise ValueError("adapted Whisper config must set checkpoint_path")
        self.checkpoint_path = Path(checkpoint).expanduser()

    def transcribe(self, audio_path: str | Path) -> str:
        raise NotImplementedError(
            f"TODO: load adapted Whisper checkpoint at {self.checkpoint_path} and implement local decoding. "
            "No adapted-checkpoint inference is implemented yet."
        )
