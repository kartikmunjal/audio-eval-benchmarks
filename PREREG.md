# Preregistration

## Question

How do text-to-speech and speech-to-text systems handle names, domain terms, and numbers, and can a spoken-form rewriter improve those outcomes?

## Categories

Names, domain terms, and numbers. The held-out category family is phone numbers, IDs, and acronyms.

## Systems

Text-to-speech and speech-to-text systems. The reinforcement learning arms use an open TTS and ASR pair. Held-out systems are used to measure transfer. Specific systems and versions are to be recorded with each result.

## Hypotheses

### H1

Failures concentrate in a few categories, and attribution splits between TTS and recognizer by category.

### H2

An SFT rewriter beats the rule-based normalizer on held-out items, measured on held-out systems.

### H3

RL against an open TTS and ASR pair improves further on that pair, with only partial transfer to commercial systems. The transfer gap is measured.

### H4

Without a value-preservation check, RL finds spoken forms the open recognizer accepts but that change the meaning. With the check, this disappears.

## Arms

- A: Rule-based normalizer.
- B: Small model prompted with no training.
- C: SFT only.
- D: SFT plus RL with round-trip reward only.
- E: SFT plus RL with round-trip reward and value check.

## Held-out category

Phone numbers, IDs, and acronyms.

## Statistics

Use paired bootstrap, apply Holm correction across four hypotheses, and use 3 to 5 seeds for RL arms. The numeric settings and thresholds are `TBD (set by Kartik before first run)`.

## Win criteria

The numeric margins and thresholds are `TBD (set by Kartik before first run)`.

## Stop rules

The numeric margins and thresholds are `TBD (set by Kartik before first run)`.
