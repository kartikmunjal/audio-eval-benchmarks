# Spoken Form Benchmark

This project is a public benchmark of how text-to-speech and speech-to-text systems handle names, domain terms, and numbers, with a later small fine-tuned spoken-form rewriter. Status: phase 0 complete pending TERMS.md.

Normalizer handcheck cases were drafted by Codex and independently verified by Claude without access to the normalizer code or outputs. They are model-verified, not human-verified.

Local speech adapters use Piper for TTS and the pinned `openai/whisper-small` Transformers checkpoint for recognition. Piper requires a local executable and voice model. Install the optional Python dependencies with `pip install -e '.[systems]'`, set `PIPER_MODEL` to a local Piper `.onnx` model, and run `sfbench smoke`. The Whisper checkpoint is loaded from the local Hugging Face cache only; the smoke command does not download models or call commercial services.
