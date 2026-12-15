"""Open systems for Phase 1a (CPU, or a single CUDA GPU per PREREG Amendment 7)."""

from __future__ import annotations

import gc
import os
from pathlib import Path
import sys
import tempfile
import types
from typing import Any

from .local import WHISPER_REVISION, track_generate, whisper_hit_cap
from ..phase1 import PRIMARY_SEED, qwen_max_new_tokens, synthesis_stop_seconds
from .manifest import PROJECT_ROOT, listed_model_files, verify_model_files

WHISPER_DIR = PROJECT_ROOT / "models" / "whisper-small"
ADAPTER_ROOT = PROJECT_ROOT / "models" / "whisper-adapters" / "b100"
MOONSHINE_DIR = PROJECT_ROOT / "models" / "moonshine-base"
COSYVOICE_DIR = PROJECT_ROOT / "models" / "cosyvoice2"
QWEN_TTS_DIR = PROJECT_ROOT / "models" / "qwen3-tts"
REFERENCE_AUDIO = PROJECT_ROOT / "data" / "reference" / "libritts-r-1089.wav"
REFERENCE_TEXT_PATH = PROJECT_ROOT / "data" / "reference" / "libritts-r-1089-transcript.txt"
COSYVOICE_REVISION = "06becc8476ae40d1cb9afe8143e7311e650a301c"
MOONSHINE_REVISION = "7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf"
QWEN_TTS_REVISION = "5d83992436eae1d760afd27aff78a71d676296fc"


def _device() -> str:
    """Return "cuda" when a CUDA GPU is visible, else "cpu". SFBENCH_DEVICE=cpu forces CPU."""
    forced = os.environ.get("SFBENCH_DEVICE")
    if forced:
        return forced
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"


def seed_everything(seed: int) -> None:
    """Reset Python, NumPy and Torch (CPU and every CUDA device) seeds."""
    import random

    import numpy as np
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def enable_deterministic() -> None:
    """Request deterministic torch kernels. Set SFBENCH_DETERMINISTIC=1 before the process starts."""
    import torch

    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    torch.use_deterministic_algorithms(True, warn_only=True)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def _all_files(directory: Path) -> list[Path]:
    return sorted(path for path in directory.rglob("*") if path.is_file())


def _read_audio_16k(path: str | Path) -> Any:
    import numpy as np
    import soundfile as sf

    audio, sample_rate = sf.read(path, dtype="float32", always_2d=True)
    mono = audio.mean(axis=1)
    if sample_rate != 16_000:
        count = max(1, round(len(mono) * 16_000 / sample_rate))
        mono = np.interp(
            np.linspace(0, max(0, len(mono) - 1), count),
            np.arange(len(mono), dtype=np.float64),
            mono,
        ).astype(np.float32)
    return mono


def _new_wav() -> Path:
    handle, name = tempfile.mkstemp(prefix="sfbench-phase1a-", suffix=".wav")
    os.close(handle)
    return Path(name)


def _reference_text() -> str:
    verify_model_files([REFERENCE_TEXT_PATH])
    return REFERENCE_TEXT_PATH.read_text(encoding="utf-8").strip()


class B100WhisperRecognizer:
    """Whisper-small plus one verified B100 LoRA merged in CPU float32."""

    def __init__(self, seed: int) -> None:
        if seed not in {11, 22, 33, 44, 55}:
            raise ValueError("B100 seed must be one of 11, 22, 33, 44, 55")
        self.seed = seed
        self.adapter_dir = ADAPTER_ROOT / f"seed_{seed}"
        verify_model_files(listed_model_files(WHISPER_DIR))
        verify_model_files([ADAPTER_ROOT / "MANIFEST.json", *_all_files(self.adapter_dir)])
        self._pipeline: Any | None = None
        self._gen_state: dict = {}
        self.last_decode: dict = {}
        self.version = (
            f"base_revision:{WHISPER_REVISION};adapter:B100-seed-{seed};"
            f"merge:peft;device:{_device()};dtype:float32"
        )
        self.name = f"openai/whisper-small+B100-seed-{seed}"

    def load(self) -> None:
        if self._pipeline is not None:
            return
        import torch
        from peft import PeftModel
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline

        processor = AutoProcessor.from_pretrained(str(WHISPER_DIR), local_files_only=True)
        base = AutoModelForSpeechSeq2Seq.from_pretrained(
            str(WHISPER_DIR), local_files_only=True, torch_dtype=torch.float32
        )
        adapted = PeftModel.from_pretrained(base, str(self.adapter_dir), is_trainable=False)
        merged = adapted.merge_and_unload()
        del adapted, base
        gc.collect()
        self._gen_state = track_generate(merged)
        self._pipeline = pipeline(
            "automatic-speech-recognition",
            model=merged,
            tokenizer=processor.tokenizer,
            feature_extractor=processor.feature_extractor,
            device=0 if _device() == "cuda" else -1,
        )

    def transcribe(self, audio_path: str | Path, *, max_new_tokens: int | None = None) -> str:
        self.load()
        generate_kwargs: dict[str, Any] = {"task": "transcribe", "language": "en"}
        if max_new_tokens is not None:
            generate_kwargs["max_new_tokens"] = max_new_tokens
        result = self._pipeline(
            {"array": _read_audio_16k(audio_path), "sampling_rate": 16_000},
            generate_kwargs=generate_kwargs,
            return_timestamps=False,
        )
        self.last_decode = dict(self._gen_state)
        self.last_decode["hit_cap"] = whisper_hit_cap(self.last_decode, max_new_tokens)
        return str(result["text"]).strip()


class MoonshineRecognizer:
    """Pinned UsefulSensors Moonshine-base model through Transformers."""

    name = "UsefulSensors/moonshine-base"

    def __init__(self) -> None:
        verify_model_files(listed_model_files(MOONSHINE_DIR))
        self.version = f"revision:{MOONSHINE_REVISION};transformers:4.57.3;device:{_device()};dtype:float32"
        self._processor: Any | None = None
        self._model: Any | None = None
        self._gen_state: dict = {}
        self.last_decode: dict = {}

    def load(self) -> None:
        if self._model is not None:
            return
        import torch
        from transformers import AutoProcessor, MoonshineForConditionalGeneration

        self._processor = AutoProcessor.from_pretrained(str(MOONSHINE_DIR), local_files_only=True)
        self._model = MoonshineForConditionalGeneration.from_pretrained(
            str(MOONSHINE_DIR), local_files_only=True, torch_dtype=torch.float32
        ).to(_device()).eval()
        self._gen_state = track_generate(self._model)

    def transcribe(self, audio_path: str | Path, *, max_new_tokens: int | None = None) -> str:
        import torch

        self.load()
        inputs = self._processor(
            _read_audio_16k(audio_path), sampling_rate=16_000, return_tensors="pt"
        ).to(_device())
        with torch.inference_mode():
            if max_new_tokens is None:
                generated = self._model.generate(**inputs)
            else:
                generated = self._model.generate(**inputs, max_new_tokens=max_new_tokens)
        self.last_decode = dict(self._gen_state)
        ended = self.last_decode.get("ended_with_eos")
        self.last_decode["hit_cap"] = None if ended is None else (not ended)
        return self._processor.batch_decode(generated, skip_special_tokens=True)[0].strip()


class Qwen3TTSTTS:
    """Qwen3-TTS zero-shot voice clone using the pinned local checkpoint."""

    name = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"

    def __init__(self) -> None:
        verify_model_files(_all_files(QWEN_TTS_DIR))
        verify_model_files([REFERENCE_AUDIO, REFERENCE_TEXT_PATH])
        self.version = f"revision:{QWEN_TTS_REVISION};device:{_device()};dtype:float32"
        self._model: Any | None = None
        self.last_synth: dict[str, Any] = {}

    def load(self) -> None:
        if self._model is None:
            import torch
            from qwen_tts import Qwen3TTSModel

            if os.environ.get("SFBENCH_DETERMINISTIC") == "1":
                enable_deterministic()

            self._model = Qwen3TTSModel.from_pretrained(
                str(QWEN_TTS_DIR), device_map=_device(), dtype=torch.float32,
                attn_implementation="eager",
            )

    def synthesize(self, text: str, voice: str = "default", *, seed: int = PRIMARY_SEED) -> Path:
        """Synthesize one item. All RNGs are reset to `seed` immediately before generation,
        so the output depends on the text and seed, not on the order of earlier items."""
        import numpy as np
        import soundfile as sf

        del voice
        self.load()
        seed_everything(seed)
        # Amendment 10.4: stop once the generated audio reaches 1.2 x the babble limit. Any clip past the
        # limit already fails, so the stop is outcome-neutral. Nothing else about generation changes.
        cap_tokens = qwen_max_new_tokens(text)
        audio, sample_rate = self._model.generate_voice_clone(
            text=text,
            language="English",
            ref_audio=str(REFERENCE_AUDIO),
            ref_text=_reference_text(),
            max_new_tokens=cap_tokens,
        )
        wav = np.asarray(audio[0], dtype=np.float32)
        stop_samples = int(round(synthesis_stop_seconds(text) * sample_rate))
        self.last_synth = {"cap_tokens": cap_tokens, "generated_samples": int(wav.shape[0]),
                           "stop_samples": stop_samples, "stopped": bool(wav.shape[0] >= stop_samples)}
        if wav.shape[0] > stop_samples:
            wav = wav[:stop_samples]
        output = _new_wav()
        sf.write(output, wav, sample_rate)
        return output


class CosyVoice2TTS:
    """Archived pinned loader; disabled from active Phase 1a configuration by Amendment 7 gate."""

    name = "FunAudioLLM/CosyVoice2-0.5B"

    def __init__(self) -> None:
        verify_model_files(_all_files(COSYVOICE_DIR))
        verify_model_files([REFERENCE_AUDIO, REFERENCE_TEXT_PATH])
        self.version = f"revision:{COSYVOICE_REVISION};device:cpu;dtype:float32"
        self._model: Any | None = None

    @staticmethod
    def _load_wav(path: str | Path, sample_rate: int) -> Any:
        import numpy as np
        import soundfile as sf
        import torch
        from math import gcd
        from scipy.signal import resample_poly

        audio, source_rate = sf.read(path, dtype="float32", always_2d=True)
        mono = audio.mean(axis=1)
        if source_rate != sample_rate:
            divisor = gcd(source_rate, sample_rate)
            mono = resample_poly(mono, sample_rate // divisor, source_rate // divisor)
        return torch.from_numpy(np.ascontiguousarray(mono, dtype=np.float32)).unsqueeze(0)

    def load(self) -> None:
        if self._model is not None:
            return
        repo = PROJECT_ROOT / "vendor" / "CosyVoice"
        matcha = repo / "third_party" / "Matcha-TTS"
        if not (repo / "cosyvoice" / "cli" / "cosyvoice.py").is_file():
            raise RuntimeError(f"Pinned CosyVoice source is missing: {repo}")
        sys.path[:0] = [str(repo), str(matcha)]
        try:
            import pyworld  # noqa: F401
        except ModuleNotFoundError:
            # The pinned config imports a training-only dataset module that
            # imports pyworld. CPU inference does not call that module.
            sys.modules["pyworld"] = types.ModuleType("pyworld")
        from cosyvoice.cli.cosyvoice import AutoModel
        from cosyvoice.utils import file_utils
        from cosyvoice.cli import frontend as cosy_frontend

        file_utils.load_wav = self._load_wav
        cosy_frontend.load_wav = self._load_wav

        # CosyVoice's optional WeText normalizer downloads an unpinned
        # ModelScope asset at construction. Keep the built-in English
        # normalization path, and avoid that unrelated network dependency.
        saved_wetext = sys.modules.pop("wetext", None)
        unavailable_wetext = types.ModuleType("wetext")

        def unavailable_normalizer(*_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError("optional WeText frontend disabled for pinned local inference")

        unavailable_wetext.Normalizer = unavailable_normalizer
        sys.modules["wetext"] = unavailable_wetext
        try:
            self._model = AutoModel(
                model_dir=str(COSYVOICE_DIR), load_jit=False, load_trt=False,
                load_vllm=False, fp16=False,
            )
        finally:
            sys.modules.pop("wetext", None)
            if saved_wetext is not None:
                sys.modules["wetext"] = saved_wetext

    def synthesize(self, text: str, voice: str = "default") -> Path:
        import soundfile as sf

        del voice
        self.load()
        generated = next(self._model.inference_zero_shot(
            text, _reference_text(), str(REFERENCE_AUDIO), stream=False,
            text_frontend=False,
        ))["tts_speech"]
        output = _new_wav()
        sf.write(output, generated.detach().cpu().squeeze().numpy(), self._model.sample_rate)
        return output
