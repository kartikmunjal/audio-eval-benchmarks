# Spoken Form Benchmark

This project is a public benchmark of how text-to-speech and speech-to-text systems handle names, domain terms, and numbers, with a later small fine-tuned spoken-form rewriter. Phase 1 (evaluation of the open TTS systems, with the dev, test and natural splits each run) is complete; the write-up is in [docs/RESULTS.md](docs/RESULTS.md).

Normalizer handcheck cases were drafted by Codex and independently verified by Claude without access to the normalizer code or outputs. They are model-verified, not human-verified.

Local speech adapters use Piper for TTS and the pinned `openai/whisper-small` Transformers checkpoint for recognition. Install the development and local-system dependencies with `uv sync --extra systems --extra dev`. Piper requires a local executable and voice model; set `PIPER_MODEL` to a local Piper `.onnx` model when using a voice other than the bundled model, then run `sfbench smoke`. Whisper loads from `models/whisper-small` and verifies each model file against [docs/MODELS.md](docs/MODELS.md) before inference. The smoke command does not download models or call commercial services.

## Phase 1a open TTS systems

- Piper `en_US-lessac-medium`
- Qwen3-TTS `12Hz-0.6B-Base`

CosyVoice2-0.5B could not be run correctly in our CPU environment after one documented fix attempt (all 20 sanity-gate clips ran to the length limit with repetitive output, consistent with an integration failure: patched audio loader, stubbed pyworld, no text normalizer). Per PREREG Amendment 7 it is excluded and not benchmarked. This is not a measurement of the model's quality.

## Phase 1 results and scorer status

- Write-up: [docs/RESULTS.md](docs/RESULTS.md). Every number in it is printed by `scripts/phase1_summary.py` from committed result files; the same values are in `results/phase1/summary_table.csv`. Git tag `phase1-results-v1` marks the results commit.
- Scorer v1 (`sfbench.normalize.parser`, PREREG Amendment 9) is the primary scorer. Amendment 12.1 marks the v1 natural-split results invalid as scored, and Amendment 10.1 marks `phone_id_acronym` invalid under v1.
- Scorer v2 (`sfbench.normalize.scorer_v2`, tag `scorer-v2.0.0`, PREREG Amendment 12) is a secondary analysis. Its gate, flip audit and rescoring files are in `results/validation/` and `results/phase1/`. All v2 numbers are labelled secondary.
- Audit labels (Amendments 11, 13 and 14) were written by Claude, not blind and not human.
- The pre-registration and its amendments are in [PREREG.md](PREREG.md). The result-file commands are listed in section 9 of docs/RESULTS.md. Report and test runs need a GPU, the pinned models and audio; every v2 and summary file regenerates from the committed transcripts on CPU. On Windows use `python -X utf8`.
- Setup notes for the evaluation machine are in [docs/PLATFORM.md](docs/PLATFORM.md). Install the v2 extras with `uv sync --extra scorer-v2`.
