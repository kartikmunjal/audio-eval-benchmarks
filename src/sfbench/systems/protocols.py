"""Small protocols shared by speech system adapters and the smoke runner."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

AudioPath = str | Path


@runtime_checkable
class TextToSpeech(Protocol):
    name: str
    version: str

    def synthesize(self, text: str, voice: str) -> AudioPath: ...


@runtime_checkable
class Recognizer(Protocol):
    name: str
    version: str

    def transcribe(self, audio_path: AudioPath) -> str: ...
