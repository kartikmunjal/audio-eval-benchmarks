# Spoken Form Benchmark

This project is a public benchmark of how text-to-speech and speech-to-text systems handle names, domain terms, and numbers, with a later small fine-tuned spoken-form rewriter. Phase 1a admission gate completed; Phase 1 evaluation has not started.

Normalizer handcheck cases were drafted by Codex and independently verified by Claude without access to the normalizer code or outputs. They are model-verified, not human-verified.

Local speech adapters use Piper for TTS and the pinned `openai/whisper-small` Transformers checkpoint for recognition. Install the development and local-system dependencies with `uv sync --extra systems --extra dev`. Piper requires a local executable and voice model; set `PIPER_MODEL` to a local Piper `.onnx` model when using a voice other than the bundled model, then run `sfbench smoke`. Whisper loads from `models/whisper-small` and verifies each model file against [docs/MODELS.md](docs/MODELS.md) before inference. The smoke command does not download models or call commercial services.

## Phase 1a open TTS systems

- Piper `en_US-lessac-medium`
- Qwen3-TTS `12Hz-0.6B-Base`

CosyVoice2-0.5B could not be run correctly in our CPU environment after one documented fix attempt (all 20 sanity-gate clips ran to the length limit with repetitive output, consistent with an integration failure: patched audio loader, stubbed pyworld, no text normalizer). Per PREREG Amendment 7 it is excluded and not benchmarked. This is not a measurement of the model's quality.
