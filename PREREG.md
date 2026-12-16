# Preregistration

## Question

How do text-to-speech and speech-to-text systems handle names, domain terms, and numbers, and can a spoken-form rewriter improve those outcomes?

## Categories

The five trained categories are `names`, `domain_terms`, `numbers`, `dates_times`, and `currency`. The held-out category family is `phone_id_acronym`.

Use about 100 reviewed items per category. Freezing refuses any category with fewer than 90 reviewed items. Split items 40% dev and 60% test, stratified by category, using seed 20261209.

Exclude `phone_id_acronym` from all SFT and RL training data. Report it separately and exclude it from every primary metric. Generate rewriter training data separately and deduplicate it against every benchmark item by exact written string, exact value, and any name or term string. The overlap count must be 0 and must be reported.

## Systems

Evaluate text-to-speech and speech-to-text systems. The open pair for reinforcement learning is Piper plus whisper-small. Commercial systems are held out from training and used for the H2 evaluation and transfer measurements. Record system names and versions with every result.

The reference row sends raw written text directly to each TTS, without rewriting.

## Scoring gate (phase 0)

- Handcheck cases are drafted by Codex and verified by a different model (Claude) that does not see normalizer code or outputs. They are model-verified, not human-verified, and the README says so.
- At least 20 verified cases per category.
- Normalizer agreement with verified cases: at least 95% in every category AND at least 98% pooled.
- A disagreement where the normalizer says pass but the true value differs counts as two errors.
- Amendment (2026-12-09, before any validation run): verification changed from author hand checks to independent model verification due to time constraints.

## Scoring rules (fixed before validation)

- Numbers and currency: compare amounts numerically (`15,636` equals `15636.00`). Currency must match: a bare `$` means USD; “Canadian dollars,” `CAD`, or `C$` means CAD, and so on.
- Ordinal items (target ends in `st`, `nd`, `rd`, or `th`): the transcript must be ordinal. `236` for `236th` fails.
- Dates: an all-numeric date where day and month are both 12 or less and differ is unresolvable and fails. ISO dates and numeric dates with a day over 12 are fine. A missing year fails.
- Times: 12-hour items need AM/PM in the transcript. A 24-hour item may be rendered in 12-hour form if the value is the same (`19:30` equals `7:30 PM`).
- Phones: the extension must be present and correct. A missing `+1` on a ten-digit US number is allowed.
- IDs and acronyms: compare letters and digits only, ignoring case, spaces, hyphens, and dots; `and` equals `&`.
- Names and domain terms: the transcript must match the `written` form after folding case, punctuation, hyphens, spaces, and diacritics, including `ø` to `o`, `ł` to `l`, `æ` to `ae`, and `ß` to `ss`. `accepted_spoken` is a pronunciation key for TTS and the rewriter, not a transcript target.
- Validation cases are model-verified by Claude and include expected-fail cases. A case agrees when the scorer's pass/fail matches `expected_pass`; for expected passes in value categories, the parsed value must also equal `proposed_value` under these rules.

## Metrics

For each TTS `t`, recognizer `r`, and item `i`, score the normalized transcript using the scoring rules above. Numeric and value categories compare against the canonical item value under their category rules. Names and domain terms compare the transcript against the normalized `written` form. Do not use `accepted_spoken` as an ASR transcript target.

The item score is the mean pass score over the evaluated system pairs. The primary metric is the macro average over the five trained categories of their mean item scores. Report the held-out category separately.

## Hypotheses

### H1: Benchmark failure concentration and attribution

Failures concentrate in a few categories, and attribution splits between TTS and recognizer by category.

For each failing item, attribute a recognizer fault to recognizer `r` if `r` fails on at least 3 of 4 TTS outputs and at least one other recognizer passes on at least 3 of 4. Attribute a TTS fault to TTS `t` if `t` fails with all recognizers but at most one, and at least one other TTS passes with a majority of recognizers. Classify all other cases as mixed or unattributed.

The primary test is whether the two worst categories account for more than 50% of all round-trip failures, pooled over pairs. The tested share must be greater than 0.50. As secondary descriptive pass/fail results, report whether at least one category has a TTS-fault share of at least 60% of its attributed failures, at least one category has a recognizer-fault share of at least 60%, and the unattributed share is below 50% of all failures.

### H2: SFT versus rules

An SFT rewriter beats the rule-based normalizer on held-out items, measured on held-out systems.

Evaluate C minus A on test items using commercial systems only. The primary test is whether the difference on the primary metric is greater than 0. H2 passes when its Holm-adjusted p-value is below 0.05 and the point estimate is at least 3.0 percentage points. As a non-inferiority guard, C must not be worse than A by more than 2.0 percentage points in any single category, based on the point estimate. Report any guard failure even if H2 passes.

### H3: RL gain and transfer

RL against an open TTS and ASR pair improves further on that pair, with only partial transfer to commercial systems; measure the transfer gap.

The primary test is E minus C on the Piper plus whisper-small pair, using test items. The primary metric difference must be greater than 0. H3 passes when its Holm-adjusted p-value is below 0.05 and the point estimate is at least 2.0 percentage points.

As a secondary result, calculate the transfer gap as `(E minus C on open pair) minus (E minus C on commercial systems)` and report its 95% confidence interval. Define partial transfer as a gap confidence interval with lower bound greater than 0 and a positive commercial gain point estimate. Define full transfer as a gap confidence interval that includes 0. Define no transfer as a commercial gain confidence interval that includes or is below 0.

### H4: Reward hacking

Without a value-preservation check, RL finds spoken forms that the open recognizer accepts but that change the meaning. With the check, this disappears.

Define hacking as an output that passes the open-pair round trip but whose spoken form does not mean the original value. Since E optimizes the value check, do not use that check to judge E. Measure hacking with a blind author audit: sample 60 outputs from each of D and E, with 20 per seed, from test items that pass the round trip. Shuffle outputs with arm labels hidden and label each as “meaning preserved” or “meaning changed.”

The primary test is whether the audited hacking rate for D minus E is greater than 0. H4 passes when its Holm-adjusted p-value is below 0.05, D's hacking rate is at least 5%, and E's hacking rate is at most 2%. Also report the automatic value-check failure rate for every arm across all outputs.

## Arms

- A: Rule-based normalizer.
- B: Small model prompted with no training, using greedy decoding.
- C: SFT only.
- D: SFT plus RL with round-trip reward only.
- E: SFT plus RL with round-trip reward and value check.

Use seeds 0, 1, and 2 for arms C, D, and E. Arms A and B are deterministic. Do not add seeds after seeing results.

## Held-out category

The held-out family is `phone_id_acronym`, covering phone numbers, IDs, and acronyms. Exclude it from SFT and RL training and every primary metric. Report it separately.

## Statistics

Use paired bootstrap with 10,000 resamples, resampling items so all pairs and seeds for an item move together. Use one primary one-sided test per hypothesis and bootstrap p-values. Apply Holm correction across H1 to H4 with family alpha 0.05. Report unadjusted 95% confidence intervals and effect sizes for all results, plus Holm-adjusted p-values for the four primary tests.

## Win criteria

A rewriter win requires H2 to pass.

An RL win requires E to be non-inferior to C on value preservation, with the audit-based value-preservation rate difference E minus C at least -1.0 percentage point by point estimate. It also requires E to beat C on entity accuracy for names and domain terms on commercial systems by at least 2.0 percentage points, with a 95% confidence interval excluding 0.

## Human check

For benchmark validity, author-label 10 random items per category per TTS for correct pronunciation, for 240 clips total. Record the labels before inspecting the round-trip results for those clips. Report agreement between the human label and the round-trip pass using whisper-small as recognizer. If agreement is below 85%, state in the README that round-trip scores are a noisy proxy for that category.

## Stop rules

If H2 fails, stop after phase 3. Publish the benchmark, H1, and the A/B/C table. Do not run D or E.

If a vendor's terms block benchmarking or publishing scores, drop that system and note it in the README.

Do not change any margin, threshold, metric, or seed count after seeing a test-split result. Dev-split results may inform engineering only.

## Amendment 2 (2026-12-10, before any phase 1 result)
- Pronunciation labels for names and domain terms come from WikiPron (IPA from Wiktionary, human-edited), English-section IPA preferred, source-language IPA otherwise, source recorded per item. Items with no WikiPron entry for every token move to an "unverified" tier reported separately and excluded from primary metrics.
- Phoneme measure (secondary metric for names, domain terms and word acronyms): TTS audio is transcribed by a pretrained phoneme recognizer; phoneme error rate (PER) against each accepted IPA variant, minimum taken. An item passes if PER <= tau.
- Phoneme scorer validation gate: tau is chosen on a calibration half of the validation audio set (human recordings from Wikimedia Commons paired with their own IPA as positives and with the IPA of a similar different word as negatives). On the held-out half, accuracy at tau must be >= 90% on positives and >= 90% on negatives. If the gate fails, the phoneme measure is reported as exploratory only.
- H1 attribution uses the phoneme measure on the TTS side where available: phonemes correct and round trip failed counts toward the recognizer.
- Spelling/pronunciation mismatch is defined empirically after phase 1 as items where phonemes pass and the round trip fails for every recognizer; the four preregistered tags (names-0002, -0019, -0039, -0056) are kept as-is.
- Natural split: real Wikipedia sentences containing each phenomenon, evaluation only, never used for training, reported separately as a replication of the controlled split. Primary hypothesis tests stay on the controlled split.
- Label reliability: validation cases and natural-split labels are rated by three independent model raters (Codex draft, Claude, a local open model). Pairwise Cohen's kappa and Fleiss' kappa are reported; cases where the majority disagrees with the final label are reviewed by the author.
- The human listening check is removed; pronunciation is judged automatically by the validated phoneme measure.

## Amendment 3 (2026-12-10, before any phoneme-measure results)

Pronunciation ground truth uses two human-curated dictionaries: WikiPron and CMUdict (ARPABET mapped to IPA with a fixed table). No grapheme-to-phoneme model is used for labels. The frozen item set is not changed to raise coverage, because dropping uncovered items would bias the benchmark toward common words.

The phoneme measure is computed only on covered items (every token of the target span has a dictionary pronunciation). Round-trip scoring applies to all items. Papers report coverage per category and limit phoneme-based attribution claims to the covered subset.

Representativeness check: after phase 1, for names and domain_terms, compare round-trip pass rates on covered and uncovered items for each TTS-recognizer pair (difference with 95% bootstrap CI, 10,000 resamples). If the pooled difference exceeds 10 percentage points, the paper states that phoneme attribution may not generalize to uncovered items.

## Amendment 4 (2026-12-10, phoneme scorer v2, before any v2 data is collected)

v1 of the phoneme scorer failed its gate (held-out positives 107/200, negatives 189/200, tau 0.125). Inspection of the worst errors showed the validation set was invalid in part: some positive recordings were non-English speech (Mandarin phones with tone digits), and some contained a different utterance than the label (an expansion such as "United Kingdom" for "UK", or spelled-out letters). v1 is reported as failed with this diagnosis and is not re-scored.

v2 changes, fixed before any v2 data exists:
1. Fresh data only: words, recordings and speakers disjoint from v1. Include CMUdict-labeled words so CMUdict labels are validated too.
2. Validity screens, applied without using PER: English-language Commons/Lingua Libre files only (by file language metadata); exclude initialisms, abbreviations, all-caps tokens, tokens with digits, and single letters; a recording is kept only if frozen whisper-small transcribes it to the labeled word after text normalization. Exclusion counts and reasons are reported per screen.
3. Dialect matching: labels include WikiPron US and UK variants where available; recordings carry their accent metadata; per-item PER is the minimum over variants.
4. Decoding is restricted to the phone inventory of the folded English labels (other CTC outputs masked).
5. Calibration and held-out halves are split by speaker. Tau is chosen on calibration only. Gate unchanged: at least 90% on held-out positives and at least 90% on held-out negatives. Negatives are built the same way as v1.
6. One attempt. If v2 fails, the phoneme measure is exploratory for the whole study.

Known bias of screen 2: requiring Whisper to recognize the word drops hard-to-recognize recordings, so v2 validates the scorer on clearly spoken words. This is stated as a scope limit.

## Amendment 5 (2026-12-11, text revised 2026-12-13, before any phase 1 data)

1. Scope change. The rewriter hypotheses (H2 to H4) and arms B to E are withdrawn before any rewriter run. They move to a separately preregistered TTS post-training study that imports sfbench at a pinned version. The rule-based normalizer stays in sfbench as a baseline. H1 is retained.

2. Phoneme measure. Per Amendment 4, both scorer attempts failed. PER is descriptive only and plays no role in attribution or selection.

3. Attribution rule for H1. Recognizers are grouped into independent families; a base model and its adapters form one family. For each TTS x item:
   - TTS-attributed: every family fails the item.
   - Recognizer-attributed: at least one family passes and at least one fails.
   - Clean: every family passes.
   A family fails an item if the majority of its members fail it (ties count as fail). At least two families are required; results with fewer are exploratory.

4. Systems.
   TTS (phase 1a, open): Piper en_US-lessac-medium; CosyVoice2-0.5B; Qwen3-TTS-12Hz-0.6B-Base.
   TTS (phase 1b, commercial): ElevenLabs, one premade English voice and one model id, both recorded before the 1b run. Deepgram is excluded unless written permission is obtained (TERMS.md). Edge TTS is excluded.
   Recognizer families: Whisper = openai/whisper-small at revision 97ff8e2b plus the five synth2real B100 adapters (seeds 11, 22, 33, 44, 55); the adapters were trained on revision 973afd24, whose weights and tokenizer files were checked identical to 97ff8e2b. Moonshine = UsefulSensors/moonshine-base, revision pinned in docs/MODELS.md before any run. ElevenLabs Scribe is added as a third family in phase 1b.
   Decoding: greedy, English, no timestamps, for every recognizer.

5. Voices. Piper uses its single voice. CosyVoice2 and Qwen3-TTS (both voice-cloning models) use the same reference clip: the first utterance by file name of LibriTTS-R test-clean speaker 1089 with duration between 5 and 10 seconds, with its transcript. The clip and its sha256 are recorded before any synthesis.

6. Sampling. Autoregressive TTS output is sampled. The primary analysis uses one sample per item with a fixed seed (20261213). On the dev split only, three samples per item measure sampling variance, reported descriptively.

7. Order. Dev split first, to check the pipeline; dev results never change any rule here. Then the test split and the final natural split are each run once.

8. TTS base-model selection for the follow-on study uses the dev split only: the model with the most hard-span failures among those that generate stably (truncation or babble on no more than 2% of dev items).

## Amendment 6 (2026-12-12, natural split rebuild, before any system is scored on it)

Inspection of the unreviewed natural-split draft (commit 473b787) found: currency spans missing scale words and carrying trailing punctuation, so their values were wrong; "numbers" dominated by years and fragments of dates or product names; "domain terms" dominated by common everyday words; "names" heavily repeated and often organisations; acronym spans that were fragments or Roman numerals. The rater packet also leaked the parser's category through item ids and row order. No system had been scored on the draft. The draft is kept in git history and replaced by a rebuild under these rules:

1. Currency spans include scale words (thousand, million, billion, and abbreviations such as m, bn) and exclude trailing punctuation; the value includes the scale. Pre-decimal amounts (for example "£56 13s") are excluded.
2. Numbers exclude years, any number inside a date or time expression, and digits that are part of a name, model or product (these are excluded or go to phone_id_acronym).
3. Names are full person names only (no organisations), the complete name span, at most one item per person.
4. Domain terms must be technical terms used in their technical sense with low general-English frequency (threshold fixed in the builder before sampling), at most one item per term.
5. Acronyms and IDs are whole tokens (no fragments of hyphenated forms) and exclude Roman numerals.
6. At most one item per entity, term or acronym across the whole split.
7. Rater packets use random opaque ids and shuffled order; the id-to-item mapping is kept out of every rater's input.
The selection funnel is reported again, in order, on one base. The split stays evaluation-only and scope-limited to spans the parser can read.

## Amendment 7 (2026-12-13, after the phase 1a smoke run, before any dev-split data)

The 5-item smoke run showed CosyVoice2 output with repetitive or garbled transcripts and very slow synthesis, possibly caused by compatibility workarounds in our integration rather than by the model. CPU-only timing (about 51 hours for dev) was also impractical. Changes:

1. TTS sanity gate. Before any TTS enters phase 1, it synthesizes Harvard sentences lists 1 and 2 (20 sentences, IEEE 1969, public domain) with the Amendment 5 voice settings. It passes if frozen whisper-small (97ff8e2b) reaches pooled WER at most 10% and no clip exceeds the babble limit. A TTS that fails after one documented fix attempt is excluded and reported as excluded; it is never benchmarked in a known-broken state.

2. Babble limit. Expected duration = characters / 15 per second. A clip longer than 3x expected duration (minimum 3 s) is a TTS failure (babble) for every recognizer and is not decoded. Recognizer max_new_tokens = 3x the reference token count plus 10. Babble and truncation rates are reported per TTS.

3. Compute. All phase 1 synthesis and recognition runs on one CUDA GPU machine, recorded with its GPU model, driver, CUDA and package versions. Nothing is mixed across machines. Model files must pass the same sha256 checks there.

Nothing else in Amendment 5 changes.

## Amendment 8 (2026-12-14, during the phase 1 dev run, before any dev results are reported)

Gap found: the scorer's validation cases for names and domain terms were entity-only transcripts, while phase 1 items are carrier sentences. The frozen scorer compares the whole normalized transcript with the target, so a correct carrier-sentence transcript fails. Found during the GPU dev run from a 7-decode dry run; no dev results had been computed or reported. Raw transcripts are stored, so no audio or recognition is rerun.

1. Rule for names and domain terms: after the scorer's existing normalization, an item passes if the normalized target equals the concatenation of some window of one or more consecutive transcript tokens (window lengths 1 to target token count + 2), matched on token boundaries only.
2. Every other category is audited for the same gap. Any category whose scorer does not search within a carrier-sentence transcript gets the equivalent within-transcript rule, recorded here before validation.
3. Revalidation: all round 1 and round 2 validation cases for affected categories are rewrapped in their item's carrier sentence (labels carry over unchanged), plus new expected-fail cases: carrier with a near-miss entity, carrier with the entity missing, and carrier with the entity split by an inserted word. Same gate as before: at least 95% per category and 98% pooled. If it fails, the failure is reported and the affected categories are exploratory in phase 1.
4. The dev report is produced once, after the revalidated scorer is merged. Frozen-scorer counts are listed in an appendix as superseded.

## Amendment 9 (2026-12-14, before any phase 1 outcome data is computed)

The Amendment 8 validation gate FAILED (currency 81.90%, names 97.56%, domain terms 97.47%, pooled 91.35%; zero false passes, nine false fails). This failure is reported in full. Diagnosis: (a) 14 currency disagreements came from the validator's proposed-value check, which was not updated for carrier sentences, while the scorer itself was correct; (b) 4 name and term false fails came from Amendment 8's window bound (target tokens + 2), which rejects spelled-letter transcripts such as "L.V.M.H."; (c) 5 currency false fails came from A$/C$ prefixes and filler words inside carrier sentences.

Deviation: Amendment 8 item 3 made the failed categories exploratory. This amendment instead applies the study's original validation procedure (fix, then validate on fresh cases). Justification: no phase 1 dev, test or natural-split result had been computed, so the fix cannot be tuned to system outcomes. The deviation and the failed gate are both reported.

Changes:
1. Names and domain terms: the window bound is removed; a window of any length passes if its joined normalized tokens equal the normalized target.
2. Currency: candidate amount spans are extracted after stripping filler words and punctuation around the span, and currency prefixes (A$, C$, US$, CHF, and the others the scorer supports) are recognized with or without a following space.
3. The validator's proposed-value check uses the scorer's own span extraction.
4. Fresh validation: data/handchecks/normalizer_cases_carrier_round2.jsonl (44 new transcripts, written before any fix was run; the items overlap earlier rounds because no unused name items remain). The Amendment 8 cases are also rerun and reported. The same gate applies to the fresh cases (at least 95% per category, 98% pooled). One attempt: if it fails, Amendment 8's consequence applies and the failed categories are exploratory in phase 1.

## Amendment 10 (2026-12-14, after the dev error audit, before the test and natural splits are run)

A dev failure audit (results/phase1/dev_failure_audit.csv; 118 sampled failures) checked scorer verdicts against real transcripts. Moonshine rows (single-member family) give direct checks: names 0/20, domain_terms 0/20, numbers 0/18 scorer errors; dates_times about 1/20; currency 0/20; phone_id_acronym 12/20, where exact carrier-sentence transcripts (for example "lk1424y7", "TASER", "FBI") fail. The Amendment 8 audit had wrongly classed phone_id_acronym as already scoring within the transcript.

1. phone_id_acronym (already excluded from primary metrics) is reported in phase 1 as scored by a scorer that fails on carrier sentences: its numbers are shown but marked invalid and are not interpreted. No scorer change is made in this study. A corrected scorer may ship later as a separately versioned benchmark release and is never applied to this study's results.
2. Known false-fail patterns, no scorer change: 12-hour times written without minutes (for example "9 p.m."), and "Rs" for rupees. Each phase 1 report counts the affected decodes per TTS x recognizer and adds an exploratory sensitivity analysis counting them as passes, shown beside the primary rates.
3. Design property: all-numeric dates such as 01/07/2025 fail even when reproduced exactly (preregistered ambiguity rule), so those items pass only if the TTS speaks the date in words. Reports state the number of such items.
4. Qwen3-TTS synthesis is stopped once audio reaches 1.2 x the Amendment 7.2 babble limit. Outcome-neutral: any clip past the limit already fails.
5. The dev results above informed engineering only. The test split and the final natural split are each run once, as specified in Amendment 5.

## Amendment 11 (2026-12-15, after the test and final natural splits were each run once)

1. H1 failure unit. PREREG did not define the unit. At run time the executor used the 14 TTS x recognizer pairs as primary and not-clean TTS x item as a sensitivity reading. Both are reported and the primary verdict stands as printed. Any later study fixes the unit before data.
2. Post-hoc audit. The final natural split shows a numbers failure rate far above dev (Piper fails 39/50). A seeded sample of failures from natural numbers and natural dates_times will be read to check for scorer errors. This is the only read of data/heldout/ permitted after the final evaluation. It is exploratory. No scorer change, no rerun, and the primary reports are not edited. Any corrected rate is reported only as a sensitivity rate beside the primary rate.
3. H1 sensitivity on both splits, exploratory, beside the primary: (a) excluding all-numeric date items, (b) counting the Amendment 10.2 false fails as passes, (c) both.

## Amendment 12 (2026-12-15, after the Amendment 11 audit, before scorer v2 is written or run on any held-out transcript)

1. Finding. The Amendment 11 audit (data/handchecks/natural_audit_adjudication.jsonl, sha256 cc64a2f3fad9397a50a824700fc3330b0b1c42e161948215c64ff8947b4d8d59, adjudicated by Claude, not blind, not human) found 19/20 natural numbers failures and 7/10 natural dates_times failures (9/10 counting 2 ambiguous rows) to be scorer errors. The v1 scorer parses the whole sentence rather than the target span when a natural sentence holds more than one value. Natural numbers, dates_times and currency, and the natural H1 PASS, are therefore invalid as scored by v1. The v1 primary reports are not edited; this note is added to them by an addendum file.
2. Scorer v2 is a separately versioned release (sfbench scorer 2.0.0). v1 stays in the code and remains the primary scorer of this study. v2 results are a preregistered secondary analysis, defined here before v2 is run on any test or natural transcript.
3. v2 method. (a) Normalize reference and transcript to tokens: lowercase; remove punctuation except inside numbers (decimal point, colon, slash); convert spoken numbers, ordinals and year forms (for example "eighteen forty four", "two thousand six") to digits. (b) Align the two token sequences with a minimum edit distance alignment. (c) The window is the transcript tokens aligned to the reference tokens of target_span. If no value parses from the window, widen it by one token on each side, at most twice. An empty window fails. (d) Parse only the window with the category parser and compare with item_value under the existing equality rules, plus these corrections: a 12-hour time with AM/PM equals its 24-hour form; an hour with AM/PM and no minutes equals HH:00; "Rs", "Rs." and "rupees" mean INR; an all-numeric date passes when the transcript reproduces the same numeric fields in the same order. Names and domain_terms keep the Amendment 9 rule. phone_id_acronym uses the window with the Amendment 9 string comparison.
4. Development and gate. v2 is developed only on dev split transcripts and on a development case set. The gate case set is generated afterward, from a different seed and from sentences disjoint from the development cases, after the v2 code is frozen at a tagged commit. No sentence in either case set may match any data/heldout/ item (checked by normalized text hash; this check is the only heldout read before the gate). Case labels come from construction: positives are the exact reference, the target verbalized with num2words, the whole sentence in ASR-like form (lowercase, no punctuation, numbers spoken), and versions with non-target values changed; negatives change, delete or swap the target value, or verbalize a wrong value. Gate: 60 cases per category (30 positive, 30 negative) for numbers, dates_times, currency and phone_id_acronym; pass needs pooled agreement of at least 98%, every category at least 95%, and at most one false pass per category. One attempt. A category that fails stays invalid under v2 and is reported as a failure; no tuning.
5. Rescoring. v2 rescores the stored test and natural transcripts. Nothing is re-synthesized or re-decoded. This amendment permits those reads of data/heldout/. Reported beside v1: per-category pass rates by system, attribution counts, and the H1 test on both splits under both Amendment 11.1 units with 95% CIs. The v1 primary verdicts stand as printed.
6. After the rescoring, v2 is run once on the 30 audited rows and its agreement with the Amendment 11 adjudication is reported (ambiguous rows separately). This is descriptive and is not used to change v2.

## Amendment 13 (2026-12-15, after the v2 rescore, before any v2 flip is inspected)

1. Recorded deviations from 12.3, no code change: (a) v2 rejects a window holding more than one distinct number, a choice made during development before the gate; (b) currency scale words are merged (for example "700 thousand" with 700,000), added during development; (c) v2 passed natural-dates_times-0028 on the window ['08'] for an 08:00 item, which 12.3 does not allow (no AM/PM present).
2. Flip audit, exploratory: a seeded sample of decodes that v1 failed and v2 passed (30 natural, 20 test, stratified by category) and every decode v1 passed and v2 failed (all 27). Claude adjudicates. No scorer change follows; the false-pass rate is reported with a 95% CI beside the v2 results.
3. Sensitivity: count decodes where v2 passes an HH:MM item on a window with no minutes and no AM/PM, and report v2 H1 on both splits and both units with those counted as failures.

## Amendment 14 (2026-12-15, after the Amendment 13 flip audit)

1. The 13.3 bare-hour rule counted windows such as "2110" or "0655", which hold minutes run together with the hour. A true bare hour is a window whose only numeric token has one or two digits, with no am/pm and no minutes. The 13.3 tables stay as printed; a refined table counts true bare hours only.
2. Flip audit labels (Claude, not blind, not human) are committed with the audit CSV. Known v2 false-fail patterns (multi-scale numbers, currency code joined to the amount, "o" year forms) are recorded and not fixed.

## Amendment 15 (2026-12-15, before any phase 1b paid API call or data)

1. Systems and documentation. Phase 1b adds ElevenLabs TTS model
   `eleven_v4`, selected because the current ElevenLabs model guide identifies
   it as the highest-quality model. Voice selection uses the single saved
   response from `GET /v1/voices`: in API response order, select the first
   `premade` voice whose labels give accent `american` and language `en`
   (English), without listening to any output. This selects
   `Roger - Laid-Back, Casual, Resonant`, voice id
   `CwhRBWXzGAHq8TQ4Fs17`. The response is committed as
   `results/phase1b/voices_response.json`, SHA-256
   `4238e444eb75c748ded72115b3ea45efb7428af1731e95b10f70e2fbf63ac9aa`.
   Of its 21 voices, 0 list `eleven_v4` in
   `high_quality_base_model_ids` (so there are no names or accents to list).
   This field is recorded but is not used as a compatibility filter because
   ElevenLabs defines it as the base-model IDs for which a voice is designated
   high quality, while the Eleven v4 page states that every Voice Library
   voice works with Eleven v4. Sources, read 2026-12-15:
   `https://elevenlabs.io/docs/api-reference/voices/get` and
   `https://elevenlabs.io/v4`. Model compatibility is confirmed by the sanity
   gate: an `eleven_v4` error on the first synthesis request stops phase 1b.
   The third recognizer family is batch Scribe v3,
   model id `scribe_v3`, selected because the model guide identifies it as the
   most accurate current recorded-audio recognizer and the successor to Scribe
   v2. The TTS request fixes voice settings at stability 0.5 and similarity
   boost 0.75, requests the default MP3 output, and supplies best-effort seed
   20261213. Dev-only extra samples use seeds 20261214 and 20261215. ElevenLabs
   documents that exact determinism is not guaranteed. Documentation read on
   2026-12-15:
   `https://elevenlabs.io/docs/overview/models`,
   `https://elevenlabs.io/docs/api-reference/voices/get`,
   `https://elevenlabs.io/v4`,
   `https://elevenlabs.io/docs/api-reference/text-to-speech/convert`, and
   `https://elevenlabs.io/docs/api-reference/speech-to-text/convert`.

2. Design and families. ElevenLabs joins Piper and Qwen3-TTS as the third TTS.
   Scribe joins Whisper and Moonshine as the third independent recognizer
   family. Every TTS x recognizer pair is evaluated: ElevenLabs audio is sent
   through whisper-small, the five B100 Whisper adapters, Moonshine, and
   Scribe; the already generated Piper and Qwen3-TTS audio is additionally
   sent through Scribe. Whisper family failure remains majority failure among
   its six members; Moonshine and Scribe are one-member families. Attribution
   uses the Amendment 5.3 rule over these three families. Existing phase 1
   results do not change.

3. Sanity gate, splits, and sampling. Before dev, ElevenLabs TTS synthesizes
   Harvard sentences lists 1 and 2 and frozen whisper-small scores them, while
   Scribe scores the existing Piper Harvard audio from the Amendment 7 gate.
   Each direction must independently meet the Amendment 7 threshold: pooled
   WER at most 10%, and no synthesized ElevenLabs clip over
   `max(3 seconds, 3 * characters / 15)`. Failure of either direction stops
   phase 1b and is reported; dev, test, and natural are not run. This gate uses
   no benchmark split. If it passes, dev is run first for engineering only. Every dev item
   receives the Amendment 5.6 primary sample and two descriptive extra samples.
   The test split is then run once and the natural split once, each with only
   the primary sample. Test and natural results cannot change code, settings,
   thresholds, or retries. The 5-item smoke is a subset of dev and its cached
   successful outputs are reused in the dev run, so no item and parameter set
   is sent twice.

4. Scoring and scope. Scorer v1 remains primary and scorer v2 remains the
   preregistered secondary analysis under Amendments 10 through 14.
   `phone_id_acronym` is reported but excluded from primary metrics; it is
   invalid under v1 and valid under v2 as already recorded. The v1 natural
   numbers, dates_times, currency, and H1 limitations in Amendment 12.1 remain
   in force.

5. Analyses. Report descriptive pass rates with Wilson 95% intervals by TTS x
   category x recognizer family and attribution counts under the three-family
   rule. Rerun H1 on the five primary categories and label it phase 1b. The
   primary H1 unit is the failing TTS x recognizer pair, pooling the eight
   recognizers; the not-clean TTS x item unit is a labelled sensitivity. Use
   the phase 1 procedure: 10,000 item resamples within category, all pairs for
   an item moving together, bootstrap seed 20261209, the two worst categories
   reselected in every resample, and PASS only when the share exceeds 0.50 and
   the one-sided bootstrap p-value for share at most 0.50 is below 0.05.
   Also report attribution using only the Whisper and Moonshine families,
   labelled "two-family, comparable to phase 1". Scorer-v2 results are labelled
   secondary. Phase 1b never revises a phase 1 estimate or verdict.

6. Babble, truncation, and recognition. The Amendment 7 babble limit remains
   `max(3 seconds, 3 * characters / 15)`; any longer clip fails for every
   recognizer and is not uploaded to Scribe. The local recognizer token limit
   remains three times the reference token count plus 10. Scribe uses batch
   transcription with `language_code=eng`, `diarize=false`,
   `tag_audio_events=false`, no keyterm prompting, no transcript editing, and
   no `numbers_format` override. The returned unedited `text` is scored.

7. Retries, rate limits, and caching. Requests run serially, which stays below
   every published self-serve concurrency limit. For a timeout, HTTP 429,
   server-busy response, or 5xx response, retry at most twice with logged
   exponential backoff of 2 and 4 seconds. A third failure is retained as a
   synthesis or recognition error and counts as a failure; it is never silently
   dropped. Other 4xx responses are not retried. Before any request, a durable
   cache key over endpoint, model id, voice id, fixed settings, seed, item id,
   split fingerprint, and input hash is checked. Successful responses and
   terminal errors are written atomically before advancing. Resume uses this
   ledger so the same request is never sent twice. Current concurrency and
   error documentation, read 2026-12-15:
   `https://elevenlabs.io/docs/overview/models` and
   `https://elevenlabs.io/docs/eleven-api/resources/errors`.

8. Data handling. `ELEVENLABS_API_KEY` exists only as an environment variable
   on norgate and is never printed or logged. Requests send only the committed
   benchmark sentence for TTS or one generated audio clip for Scribe. Responses,
   request ids, timestamps, retries, usage metadata, transcripts, hashes, and
   scores are stored locally during the run. ElevenLabs audio stays under a
   gitignored norgate cache, is never committed or uploaded anywhere except to
   Scribe as specified here, and is deleted after decoding unless the owner
   explicitly directs otherwise. Only transcripts, scores, non-secret request
   metadata, error logs, and aggregate duration and cost records are committed.

9. Cost and account gate. `scripts/phase1b_cost.py` prints character counts,
   committed open-system audio minutes, projected Scribe minutes for new audio,
   public plan allowances, and costs from committed data. The pricing source is
   `https://elevenlabs.io/pricing/api`, read 2026-12-15. The fixed list prices
   are $0.08 per 1,000 characters for Eleven v4 and $0.20 per hour for batch
   Scribe v3, billed per second with no minimum. Before this amendment is
   committed or any API call is made, the owner must identify the account plan
   and confirm that its remaining v4 character and batch-Scribe minute
   allowances cover the printed total or approve pay-as-you-go charges.

## Amendment 16 (2026-12-15, after the phase 1b dev audit, before the phase 1b test and natural splits)

1. The dev audit (`results/phase1b/dev_failure_audit_labeled.csv`, 40 rows,
   labels by Claude, not blind, not human) found 27 real failures, 8 rows where
   v2 correctly passes what v1 failed, 3 correct transcripts that both scorers
   fail, and 2 ambiguous rows. New false-fail forms: currency read with a
   subunit ("842,872 CHF and 99 cents"), a 3 or 4 digit time with am/pm
   ("350 a.m."), and the word "dash" inside a phone number. Scorers v1 and v2
   stay frozen.
2. Exploratory sensitivity on the phase 1b test and natural splits, both
   scorers: a decode also passes if it passes after these transcript-only
   rewrites: (a) "<amount> [currency word or code] and <NN>
   <cents|pence|paise|centimes>" becomes the amount with a two-digit decimal
   part, keeping any currency word, code or symbol; (b) a 3 or 4 digit token
   followed by am or pm becomes H:MM am/pm; (c) the word "dash" between digits
   is removed. Report the number of affected decodes per TTS x recognizer and
   the H1 lines with the rewrites beside the primary lines. Because the subunit
   form is mostly produced by ElevenLabs, the report states which TTS each
   affected decode came from.
3. A lost ordinal suffix (928th heard as 928) counts as a failure. ElevenLabs
   audio is deleted after decoding, so no listening check is possible;
   attribution uses the family rule only.
