"""Shared Phase 1 constants and pure helpers (PREREG Amendments 5 and 7)."""

from __future__ import annotations

import math
from importlib.metadata import PackageNotFoundError, version as _package_version
from pathlib import Path
import re
import subprocess
import sys
from typing import Mapping, Sequence

PRIMARY_SEED = 20261213
SAMPLE_SEEDS = (20261213, 20261214, 20261215)
BOOTSTRAP_SEED = 20261209
BOOTSTRAP_RESAMPLES = 10_000

WHISPER_FAMILY = (
    "whisper-small",
    "whisper-b100-seed-11",
    "whisper-b100-seed-22",
    "whisper-b100-seed-33",
    "whisper-b100-seed-44",
    "whisper-b100-seed-55",
)
B100_MEMBERS = WHISPER_FAMILY[1:]
MOONSHINE_FAMILY = ("moonshine-base",)
FAMILIES: Mapping[str, tuple[str, ...]] = {"whisper": WHISPER_FAMILY, "moonshine": MOONSHINE_FAMILY}
RECOGNIZERS = WHISPER_FAMILY + MOONSHINE_FAMILY
PRIMARY_CATEGORIES = ("names", "domain_terms", "numbers", "dates_times", "currency")
HELD_OUT_CATEGORY = "phone_id_acronym"


def tokens(text: str) -> list[str]:
    """Normalized word tokens used for the decode cap and the sanity-gate WER."""
    return re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", text.casefold())


def babble_limit_seconds(text: str) -> float:
    """Amendment 7.2: 3x expected duration (characters / 15 per second), minimum 3 s."""
    return max(3.0, 3 * len(text) / 15)


def is_babble(duration_seconds: float, text: str) -> bool:
    return duration_seconds > babble_limit_seconds(text)


# Amendment 10.4: Qwen3-TTS synthesis stops once the generated audio reaches 1.2 x the babble limit.
# The 12 Hz codec emits one frame per 1920 samples at 24 kHz, so one generated token is 0.08 s of audio.
BABBLE_STOP_FACTOR = 1.2
QWEN_SECONDS_PER_TOKEN = 1920 / 24000


def synthesis_stop_seconds(text: str) -> float:
    """Amendment 10.4: audio length at which Qwen3-TTS synthesis is stopped."""
    return BABBLE_STOP_FACTOR * babble_limit_seconds(text)


def qwen_max_new_tokens(text: str) -> int:
    """Smallest token count whose audio reaches the Amendment 10.4 stop length."""
    return math.ceil(round(synthesis_stop_seconds(text) / QWEN_SECONDS_PER_TOKEN, 6))


def decode_cap(reference_text: str) -> int:
    """Amendment 7.2: max_new_tokens = 3 x reference token count + 10."""
    return 3 * len(tokens(reference_text)) + 10


def family_fails(member_passes: Sequence[bool]) -> bool:
    """Amendment 5.3: a family fails an item if the majority of its members fail; ties fail."""
    failures = sum(1 for passed in member_passes if not passed)
    return 2 * failures >= len(member_passes)


def attribution(family_failures: Mapping[str, bool]) -> str:
    """Amendment 5.3: tts / recognizer / clean for one TTS x item. Needs at least two families."""
    if len(family_failures) < 2:
        raise ValueError("attribution needs at least two families")
    failed = sum(1 for value in family_failures.values() if value)
    if failed == len(family_failures):
        return "tts"
    if failed == 0:
        return "clean"
    return "recognizer"


def package_version(name: str) -> str:
    try:
        return _package_version(name)
    except PackageNotFoundError:
        return "unavailable"


def source_commit(root: str | Path) -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


def git_dirty(root: str | Path) -> bool:
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=root,
                         check=True, capture_output=True, text=True).stdout.strip()
    return bool(out)


def piper_binary(root: str | Path) -> Path:
    scripts = "Scripts" if sys.platform == "win32" else "bin"
    name = "piper.exe" if sys.platform == "win32" else "piper"
    return Path(root) / ".venv" / scripts / name


def runtime_line() -> str:
    try:
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        gpu = torch.cuda.get_device_name(0) if device == "cuda" else "none"
        return (f"device={device}; gpu={gpu}; torch={torch.__version__}; cuda={torch.version.cuda or 'none'}; "
                f"transformers={package_version('transformers')}; piper-tts={package_version('piper-tts')}; "
                f"qwen-tts={package_version('qwen-tts')}; python={sys.version.split()[0]}")
    except ImportError:
        return "torch unavailable"
