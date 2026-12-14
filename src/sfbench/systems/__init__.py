"""Speech-system protocols, local adapters, stubs, and disk cache wrappers."""

from .cache import CachedRecognizer, CachedTextToSpeech, cache_key
from .local import PiperTTS, WhisperSmallRecognizer
from .phase1a import B100WhisperRecognizer, CosyVoice2TTS, MoonshineRecognizer, Qwen3TTSTTS
from .protocols import AudioPath, Recognizer, TextToSpeech
from .stubs import (
    AdaptedWhisperRecognizer,
    DeepgramSTT,
    DeepgramTTS,
    EdgeTTS,
    ElevenLabsSTT,
    ElevenLabsTTS,
)

__all__ = [
    "AdaptedWhisperRecognizer", "AudioPath", "CachedRecognizer", "CachedTextToSpeech",
    "DeepgramSTT", "DeepgramTTS", "EdgeTTS", "ElevenLabsSTT", "ElevenLabsTTS",
    "B100WhisperRecognizer", "CosyVoice2TTS", "MoonshineRecognizer", "PiperTTS",
    "Qwen3TTSTTS", "Recognizer", "TextToSpeech", "WhisperSmallRecognizer", "cache_key",
]
