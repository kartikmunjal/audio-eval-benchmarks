"""Content-addressed disk caching for local TTS and recognizer adapters."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import threading
from contextlib import contextmanager
from .protocols import AudioPath, Recognizer, TextToSpeech

DEFAULT_CACHE_DIR = Path("cache/systems")
_locks_guard = threading.Lock()
_key_locks: dict[str, threading.Lock] = {}


def _lock_for(key: str) -> threading.Lock:
    with _locks_guard:
        return _key_locks.setdefault(key, threading.Lock())


@contextmanager
def _disk_lock(cache_dir: Path, key: str):
    lock_dir = cache_dir / "locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_dir / f"{key}.lock"
    with lock_path.open("a+b") as stream:
        try:
            import fcntl
        except ImportError:
            yield
        else:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def cache_key(system: str, version: str, voice: str, input_value: str) -> str:
    payload = json.dumps([system, version, voice, input_value], ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class CachedTextToSpeech:
    """Cache each system/version/voice/text synthesis result once per cache."""

    def __init__(self, system: TextToSpeech, cache_dir: str | Path = DEFAULT_CACHE_DIR) -> None:
        self.system = system
        self.cache_dir = Path(cache_dir)
        self.name = system.name
        self.version = system.version

    def synthesize(self, text: str, voice: str) -> Path:
        key = cache_key(self.name, self.version, voice, text)
        destination = self.cache_dir / "audio" / f"{key}.wav"
        lock = _lock_for(key)
        with lock, _disk_lock(self.cache_dir, key):
            if destination.is_file():
                return destination
            destination.parent.mkdir(parents=True, exist_ok=True)
            generated = Path(self.system.synthesize(text, voice))
            try:
                temporary = destination.with_name(f"{key}.tmp.wav")
                shutil.copyfile(generated, temporary)
                temporary.replace(destination)
            finally:
                if generated.name.startswith("sfbench-piper-"):
                    generated.unlink(missing_ok=True)
        return destination


class CachedRecognizer:
    """Cache transcripts by system/version and the audio file's content hash."""

    def __init__(self, system: Recognizer, cache_dir: str | Path = DEFAULT_CACHE_DIR) -> None:
        self.system = system
        self.cache_dir = Path(cache_dir)
        self.name = system.name
        self.version = system.version

    def transcribe(self, audio_path: AudioPath) -> str:
        audio = Path(audio_path)
        key = cache_key(self.name, self.version, "", _file_hash(audio))
        destination = self.cache_dir / "transcripts" / f"{key}.json"
        lock = _lock_for(key)
        with lock, _disk_lock(self.cache_dir, key):
            if destination.is_file():
                return json.loads(destination.read_text(encoding="utf-8"))["text"]
            transcript = self.system.transcribe(audio)
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = destination.with_suffix(".tmp")
            temporary.write_text(json.dumps({"text": transcript}, ensure_ascii=False), encoding="utf-8")
            temporary.replace(destination)
            return transcript
