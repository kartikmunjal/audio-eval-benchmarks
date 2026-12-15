# TERMS.md: vendor terms for benchmarking and publication

Drafted 2026-12-13 from the vendors' public terms pages. Final decision by Kartik Munjal (sign and date below).
Rule used throughout: anything not clearly allowed is treated as excluded.

Only text, scores and scripts are ever published. Vendor audio is never published.

## Deepgram (Aura TTS, Nova STT)

- Terms: https://deepgram.com/legal/terms (Terms of Service, last updated 2026-08-06), read 2026-12-13.
- Benchmarking allowed? **No.** The list of prohibited uses includes using the Services or any Output "for competitive purposes, including model training, benchmarking and other competitive analysis".
- Publishing scores allowed? No (follows from the above).
- Publishing audio or transcripts? Not applicable.
- **Decision: excluded from phase 1 and from all published results**, unless Deepgram gives written permission. A permission request may be sent; any reply is recorded here.

## ElevenLabs (TTS, Scribe STT)

- Terms: https://elevenlabs.io/terms-of-use (non-EEA Terms of Service, last updated 2026-10-09), read 2026-12-13.
- Prohibited Use Policy: https://elevenlabs.io/use-policy (last updated 2026-10-09).
- Benchmarking allowed? No clause in the Terms of Service restricts benchmarking, competitive analysis or publishing results.
- Output ownership: Section 4(c)(ii), the user retains rights in Output; Section 4(a), Output may be used outside the Services subject to the Terms and the Prohibited Use Policy.
- Prohibited Use Policy section 12, "Commercial and Technical Restrictions", read by Kartik Munjal on 2026-12-13: no restriction on benchmarking or publishing comparisons.
- **Decision: included (phase 1b). Publish scores and transcripts only, never audio.** API key kept in an environment variable, never in files.

## Microsoft Edge TTS (edge-tts library)

- The edge-tts library calls an undocumented Microsoft endpoint, not an official API, so no terms clearly permit this use.
- **Decision: excluded.** Any Microsoft voice would have to come from the official Azure AI Speech service, whose benchmarking terms were not confirmed. Not used in phase 1.

## Open models (licences recorded in docs/MODELS.md)

Piper en_US-lessac-medium voice, CosyVoice2-0.5B, Qwen3-TTS-12Hz-0.6B-Base, openai/whisper-small, the synth2real B100 LoRA adapters (own work), UsefulSensors/moonshine-base. Each model's licence and the licence of its voice or training data, where stated on the model card, is recorded in docs/MODELS.md before phase 1.

## Sign-off

Reviewed and decided by: ______Kartik Munjal______________  Date: ___12/13/26_______
