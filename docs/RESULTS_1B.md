# Phase 1b results: ElevenLabs and Scribe extension

## Summary
- Controlled test, v1 primary: **H1 FAIL: worst=currency,names; share=0.5047 (1679/3327); 95% CI [0.4817,0.5427]; one-sided p=0.2684; failures=names:834;domain_terms:605;numbers:275;dates_times:768;currency:845**.
- Natural v1 H1: **INVALID as scored by v1 (Amendment 12.1, in force under Amendment 15.4)**. Natural v1 numbers, dates_times, and currency rows are invalid and are not interpreted.
- Scorer v2 (secondary) test: **H1 PASS: worst=names,currency; share=0.5673 (1665/2935); 95% CI [0.5262,0.6086]; one-sided p=0.0004; failures=names:834;domain_terms:605;numbers:327;dates_times:338;currency:831**.
- Scorer v2 (secondary) natural: **H1 PASS: worst=names,currency; share=0.8349 (612/733); 95% CI [0.7616,0.8995]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:44;dates_times:54;currency:165**.
- Amendment 16 changed no H1 verdict. It rescued 109 test decodes under each scorer: 96 ElevenLabs, 12 Piper, and 1 Qwen3-TTS; it rescued 0 natural decodes.
- Adding Scribe changed v1 TTS-attributed counts (two families -> three families), all six categories: piper (test 172->122, natural 166->147); qwen3-tts (test 224->180, natural 157->137); elevenlabs (test 120->78, natural 144->124).
- On the five primary categories, the corresponding v1 counts were: piper (test 121->79, natural 116->97); qwen3-tts (test 165->124, natural 107->87); elevenlabs (test 83->41, natural 95->75).
- Per-TTS v2 pair pass-rate ranges across the eight recognizers: test piper 56.9-73.3%; test qwen3-tts 45.0-60.3%; test elevenlabs 70.8-84.4%; natural piper 77.3-91.9%; natural qwen3-tts 81.6-88.3%; natural elevenlabs 88.7-97.1%.

## 1. Scope and validity
Phase 1b adds ElevenLabs `eleven_v4` with Roger and Scribe v3 to the frozen Phase 1 design. v1 remains primary; v2 remains secondary. The controlled test and natural splits ran once. `phone_id_acronym` is reported but excluded from primary H1. Amendment 12.1 remains in force through Amendment 15.4: natural v1 numbers, dates_times, currency, and natural v1 H1 are INVALID as scored.

### H1 lines (five primary categories, pair unit)
| split | scorer | result |
|---|---|---|
| test | v1 primary | H1 FAIL: worst=currency,names; share=0.5047 (1679/3327); 95% CI [0.4817,0.5427]; one-sided p=0.2684; failures=names:834;domain_terms:605;numbers:275;dates_times:768;currency:845 |
| natural | v1 primary; **INVALID as scored by v1 (Amendment 12.1, in force under Amendment 15.4)** | H1 PASS: worst=numbers,dates_times; share=0.6083 (1615/2655); 95% CI [0.5674,0.6629]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:945;dates_times:670;currency:570; **INVALID; not interpreted** |
| test | v2 secondary | H1 PASS: worst=names,currency; share=0.5673 (1665/2935); 95% CI [0.5262,0.6086]; one-sided p=0.0004; failures=names:834;domain_terms:605;numbers:327;dates_times:338;currency:831 |
| natural | v2 secondary | H1 PASS: worst=names,currency; share=0.8349 (612/733); 95% CI [0.7616,0.8995]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:44;dates_times:54;currency:165 |

## 2. Pass rates by TTS x category x family (Wilson 95% intervals)
### test
| scorer | TTS | category | n | family | pass rate |
|---|---|---|---:|---|---|
| v1 | piper | currency | 60 | whisper | 51.7% (31/60) [39.3, 63.8] |
| v1 | piper | currency | 60 | moonshine | 53.3% (32/60) [40.9, 65.4] |
| v1 | piper | currency | 60 | scribe | 73.3% (44/60) [61.0, 82.9] |
| v1 | piper | currency | 60 | all | 46.7% (28/60) [34.6, 59.1] |
| v1 | piper | dates_times | 60 | whisper | 40.0% (24/60) [28.6, 52.6] |
| v1 | piper | dates_times | 60 | moonshine | 55.0% (33/60) [42.5, 66.9] |
| v1 | piper | dates_times | 60 | scribe | 63.3% (38/60) [50.7, 74.4] |
| v1 | piper | dates_times | 60 | all | 38.3% (23/60) [27.1, 51.0] |
| v1 | piper | domain_terms | 60 | whisper | 43.3% (26/60) [31.6, 55.9] |
| v1 | piper | domain_terms | 60 | moonshine | 33.3% (20/60) [22.7, 45.9] |
| v1 | piper | domain_terms | 60 | scribe | 75.0% (45/60) [62.8, 84.2] |
| v1 | piper | domain_terms | 60 | all | 30.0% (18/60) [19.9, 42.5] |
| v1 | piper | names | 60 | whisper | 31.7% (19/60) [21.3, 44.2] |
| v1 | piper | names | 60 | moonshine | 30.0% (18/60) [19.9, 42.5] |
| v1 | piper | names | 60 | scribe | 50.0% (30/60) [37.7, 62.3] |
| v1 | piper | names | 60 | all | 23.3% (14/60) [14.4, 35.4] |
| v1 | piper | numbers | 60 | whisper | 93.3% (56/60) [84.1, 97.4] |
| v1 | piper | numbers | 60 | moonshine | 86.7% (52/60) [75.8, 93.1] |
| v1 | piper | numbers | 60 | scribe | 85.0% (51/60) [73.9, 91.9] |
| v1 | piper | numbers | 60 | all | 71.7% (43/60) [59.2, 81.5] |
| v1 | piper | phone_id_acronym | 60 | whisper | 1.7% (1/60) [0.3, 8.9] |
| v1 | piper | phone_id_acronym | 60 | moonshine | 15.0% (9/60) [8.1, 26.1] |
| v1 | piper | phone_id_acronym | 60 | scribe | 25.0% (15/60) [15.8, 37.2] |
| v1 | piper | phone_id_acronym | 60 | all | 1.7% (1/60) [0.3, 8.9] |
| v1 | qwen3-tts | currency | 60 | whisper | 8.3% (5/60) [3.6, 18.1] |
| v1 | qwen3-tts | currency | 60 | moonshine | 8.3% (5/60) [3.6, 18.1] |
| v1 | qwen3-tts | currency | 60 | scribe | 11.7% (7/60) [5.8, 22.2] |
| v1 | qwen3-tts | currency | 60 | all | 6.7% (4/60) [2.6, 15.9] |
| v1 | qwen3-tts | dates_times | 60 | whisper | 33.3% (20/60) [22.7, 45.9] |
| v1 | qwen3-tts | dates_times | 60 | moonshine | 51.7% (31/60) [39.3, 63.8] |
| v1 | qwen3-tts | dates_times | 60 | scribe | 56.7% (34/60) [44.1, 68.4] |
| v1 | qwen3-tts | dates_times | 60 | all | 33.3% (20/60) [22.7, 45.9] |
| v1 | qwen3-tts | domain_terms | 60 | whisper | 53.3% (32/60) [40.9, 65.4] |
| v1 | qwen3-tts | domain_terms | 60 | moonshine | 43.3% (26/60) [31.6, 55.9] |
| v1 | qwen3-tts | domain_terms | 60 | scribe | 88.3% (53/60) [77.8, 94.2] |
| v1 | qwen3-tts | domain_terms | 60 | all | 35.0% (21/60) [24.2, 47.6] |
| v1 | qwen3-tts | names | 60 | whisper | 38.3% (23/60) [27.1, 51.0] |
| v1 | qwen3-tts | names | 60 | moonshine | 31.7% (19/60) [21.3, 44.2] |
| v1 | qwen3-tts | names | 60 | scribe | 66.7% (40/60) [54.1, 77.3] |
| v1 | qwen3-tts | names | 60 | all | 28.3% (17/60) [18.5, 40.8] |
| v1 | qwen3-tts | numbers | 60 | whisper | 51.7% (31/60) [39.3, 63.8] |
| v1 | qwen3-tts | numbers | 60 | moonshine | 60.0% (36/60) [47.4, 71.4] |
| v1 | qwen3-tts | numbers | 60 | scribe | 45.0% (27/60) [33.1, 57.5] |
| v1 | qwen3-tts | numbers | 60 | all | 36.7% (22/60) [25.6, 49.3] |
| v1 | qwen3-tts | phone_id_acronym | 60 | whisper | 1.7% (1/60) [0.3, 8.9] |
| v1 | qwen3-tts | phone_id_acronym | 60 | moonshine | 1.7% (1/60) [0.3, 8.9] |
| v1 | qwen3-tts | phone_id_acronym | 60 | scribe | 6.7% (4/60) [2.6, 15.9] |
| v1 | qwen3-tts | phone_id_acronym | 60 | all | 1.7% (1/60) [0.3, 8.9] |
| v1 | elevenlabs | currency | 60 | whisper | 56.7% (34/60) [44.1, 68.4] |
| v1 | elevenlabs | currency | 60 | moonshine | 56.7% (34/60) [44.1, 68.4] |
| v1 | elevenlabs | currency | 60 | scribe | 75.0% (45/60) [62.8, 84.2] |
| v1 | elevenlabs | currency | 60 | all | 45.0% (27/60) [33.1, 57.5] |
| v1 | elevenlabs | dates_times | 60 | whisper | 43.3% (26/60) [31.6, 55.9] |
| v1 | elevenlabs | dates_times | 60 | moonshine | 70.0% (42/60) [57.5, 80.1] |
| v1 | elevenlabs | dates_times | 60 | scribe | 80.0% (48/60) [68.2, 88.2] |
| v1 | elevenlabs | dates_times | 60 | all | 43.3% (26/60) [31.6, 55.9] |
| v1 | elevenlabs | domain_terms | 60 | whisper | 68.3% (41/60) [55.8, 78.7] |
| v1 | elevenlabs | domain_terms | 60 | moonshine | 50.0% (30/60) [37.7, 62.3] |
| v1 | elevenlabs | domain_terms | 60 | scribe | 96.7% (58/60) [88.6, 99.1] |
| v1 | elevenlabs | domain_terms | 60 | all | 45.0% (27/60) [33.1, 57.5] |
| v1 | elevenlabs | names | 60 | whisper | 48.3% (29/60) [36.2, 60.7] |
| v1 | elevenlabs | names | 60 | moonshine | 40.0% (24/60) [28.6, 52.6] |
| v1 | elevenlabs | names | 60 | scribe | 80.0% (48/60) [68.2, 88.2] |
| v1 | elevenlabs | names | 60 | all | 38.3% (23/60) [27.1, 51.0] |
| v1 | elevenlabs | numbers | 60 | whisper | 96.7% (58/60) [88.6, 99.1] |
| v1 | elevenlabs | numbers | 60 | moonshine | 98.3% (59/60) [91.1, 99.7] |
| v1 | elevenlabs | numbers | 60 | scribe | 96.7% (58/60) [88.6, 99.1] |
| v1 | elevenlabs | numbers | 60 | all | 93.3% (56/60) [84.1, 97.4] |
| v1 | elevenlabs | phone_id_acronym | 60 | whisper | 33.3% (20/60) [22.7, 45.9] |
| v1 | elevenlabs | phone_id_acronym | 60 | moonshine | 36.7% (22/60) [25.6, 49.3] |
| v1 | elevenlabs | phone_id_acronym | 60 | scribe | 31.7% (19/60) [21.3, 44.2] |
| v1 | elevenlabs | phone_id_acronym | 60 | all | 28.3% (17/60) [18.5, 40.8] |
| v2 (secondary) | piper | currency | 60 | whisper | 55.0% (33/60) [42.5, 66.9] |
| v2 (secondary) | piper | currency | 60 | moonshine | 55.0% (33/60) [42.5, 66.9] |
| v2 (secondary) | piper | currency | 60 | scribe | 73.3% (44/60) [61.0, 82.9] |
| v2 (secondary) | piper | currency | 60 | all | 48.3% (29/60) [36.2, 60.7] |
| v2 (secondary) | piper | dates_times | 60 | whisper | 70.0% (42/60) [57.5, 80.1] |
| v2 (secondary) | piper | dates_times | 60 | moonshine | 98.3% (59/60) [91.1, 99.7] |
| v2 (secondary) | piper | dates_times | 60 | scribe | 100.0% (60/60) [94.0, 100.0] |
| v2 (secondary) | piper | dates_times | 60 | all | 70.0% (42/60) [57.5, 80.1] |
| v2 (secondary) | piper | domain_terms | 60 | whisper | 43.3% (26/60) [31.6, 55.9] |
| v2 (secondary) | piper | domain_terms | 60 | moonshine | 33.3% (20/60) [22.7, 45.9] |
| v2 (secondary) | piper | domain_terms | 60 | scribe | 75.0% (45/60) [62.8, 84.2] |
| v2 (secondary) | piper | domain_terms | 60 | all | 30.0% (18/60) [19.9, 42.5] |
| v2 (secondary) | piper | names | 60 | whisper | 31.7% (19/60) [21.3, 44.2] |
| v2 (secondary) | piper | names | 60 | moonshine | 30.0% (18/60) [19.9, 42.5] |
| v2 (secondary) | piper | names | 60 | scribe | 50.0% (30/60) [37.7, 62.3] |
| v2 (secondary) | piper | names | 60 | all | 23.3% (14/60) [14.4, 35.4] |
| v2 (secondary) | piper | numbers | 60 | whisper | 90.0% (54/60) [79.9, 95.3] |
| v2 (secondary) | piper | numbers | 60 | moonshine | 83.3% (50/60) [72.0, 90.7] |
| v2 (secondary) | piper | numbers | 60 | scribe | 60.0% (36/60) [47.4, 71.4] |
| v2 (secondary) | piper | numbers | 60 | all | 51.7% (31/60) [39.3, 63.8] |
| v2 (secondary) | piper | phone_id_acronym | 60 | whisper | 48.3% (29/60) [36.2, 60.7] |
| v2 (secondary) | piper | phone_id_acronym | 60 | moonshine | 60.0% (36/60) [47.4, 71.4] |
| v2 (secondary) | piper | phone_id_acronym | 60 | scribe | 81.7% (49/60) [70.1, 89.4] |
| v2 (secondary) | piper | phone_id_acronym | 60 | all | 43.3% (26/60) [31.6, 55.9] |
| v2 (secondary) | qwen3-tts | currency | 60 | whisper | 8.3% (5/60) [3.6, 18.1] |
| v2 (secondary) | qwen3-tts | currency | 60 | moonshine | 8.3% (5/60) [3.6, 18.1] |
| v2 (secondary) | qwen3-tts | currency | 60 | scribe | 11.7% (7/60) [5.8, 22.2] |
| v2 (secondary) | qwen3-tts | currency | 60 | all | 6.7% (4/60) [2.6, 15.9] |
| v2 (secondary) | qwen3-tts | dates_times | 60 | whisper | 75.0% (45/60) [62.8, 84.2] |
| v2 (secondary) | qwen3-tts | dates_times | 60 | moonshine | 68.3% (41/60) [55.8, 78.7] |
| v2 (secondary) | qwen3-tts | dates_times | 60 | scribe | 90.0% (54/60) [79.9, 95.3] |
| v2 (secondary) | qwen3-tts | dates_times | 60 | all | 63.3% (38/60) [50.7, 74.4] |
| v2 (secondary) | qwen3-tts | domain_terms | 60 | whisper | 53.3% (32/60) [40.9, 65.4] |
| v2 (secondary) | qwen3-tts | domain_terms | 60 | moonshine | 43.3% (26/60) [31.6, 55.9] |
| v2 (secondary) | qwen3-tts | domain_terms | 60 | scribe | 88.3% (53/60) [77.8, 94.2] |
| v2 (secondary) | qwen3-tts | domain_terms | 60 | all | 35.0% (21/60) [24.2, 47.6] |
| v2 (secondary) | qwen3-tts | names | 60 | whisper | 38.3% (23/60) [27.1, 51.0] |
| v2 (secondary) | qwen3-tts | names | 60 | moonshine | 31.7% (19/60) [21.3, 44.2] |
| v2 (secondary) | qwen3-tts | names | 60 | scribe | 66.7% (40/60) [54.1, 77.3] |
| v2 (secondary) | qwen3-tts | names | 60 | all | 28.3% (17/60) [18.5, 40.8] |
| v2 (secondary) | qwen3-tts | numbers | 60 | whisper | 51.7% (31/60) [39.3, 63.8] |
| v2 (secondary) | qwen3-tts | numbers | 60 | moonshine | 60.0% (36/60) [47.4, 71.4] |
| v2 (secondary) | qwen3-tts | numbers | 60 | scribe | 45.0% (27/60) [33.1, 57.5] |
| v2 (secondary) | qwen3-tts | numbers | 60 | all | 36.7% (22/60) [25.6, 49.3] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 60 | whisper | 58.3% (35/60) [45.7, 69.9] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 60 | moonshine | 58.3% (35/60) [45.7, 69.9] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 60 | scribe | 60.0% (36/60) [47.4, 71.4] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 60 | all | 56.7% (34/60) [44.1, 68.4] |
| v2 (secondary) | elevenlabs | currency | 60 | whisper | 56.7% (34/60) [44.1, 68.4] |
| v2 (secondary) | elevenlabs | currency | 60 | moonshine | 56.7% (34/60) [44.1, 68.4] |
| v2 (secondary) | elevenlabs | currency | 60 | scribe | 75.0% (45/60) [62.8, 84.2] |
| v2 (secondary) | elevenlabs | currency | 60 | all | 45.0% (27/60) [33.1, 57.5] |
| v2 (secondary) | elevenlabs | dates_times | 60 | whisper | 70.0% (42/60) [57.5, 80.1] |
| v2 (secondary) | elevenlabs | dates_times | 60 | moonshine | 81.7% (49/60) [70.1, 89.4] |
| v2 (secondary) | elevenlabs | dates_times | 60 | scribe | 81.7% (49/60) [70.1, 89.4] |
| v2 (secondary) | elevenlabs | dates_times | 60 | all | 70.0% (42/60) [57.5, 80.1] |
| v2 (secondary) | elevenlabs | domain_terms | 60 | whisper | 68.3% (41/60) [55.8, 78.7] |
| v2 (secondary) | elevenlabs | domain_terms | 60 | moonshine | 50.0% (30/60) [37.7, 62.3] |
| v2 (secondary) | elevenlabs | domain_terms | 60 | scribe | 96.7% (58/60) [88.6, 99.1] |
| v2 (secondary) | elevenlabs | domain_terms | 60 | all | 45.0% (27/60) [33.1, 57.5] |
| v2 (secondary) | elevenlabs | names | 60 | whisper | 48.3% (29/60) [36.2, 60.7] |
| v2 (secondary) | elevenlabs | names | 60 | moonshine | 40.0% (24/60) [28.6, 52.6] |
| v2 (secondary) | elevenlabs | names | 60 | scribe | 80.0% (48/60) [68.2, 88.2] |
| v2 (secondary) | elevenlabs | names | 60 | all | 38.3% (23/60) [27.1, 51.0] |
| v2 (secondary) | elevenlabs | numbers | 60 | whisper | 95.0% (57/60) [86.3, 98.3] |
| v2 (secondary) | elevenlabs | numbers | 60 | moonshine | 96.7% (58/60) [88.6, 99.1] |
| v2 (secondary) | elevenlabs | numbers | 60 | scribe | 73.3% (44/60) [61.0, 82.9] |
| v2 (secondary) | elevenlabs | numbers | 60 | all | 70.0% (42/60) [57.5, 80.1] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 60 | whisper | 96.7% (58/60) [88.6, 99.1] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 60 | moonshine | 100.0% (60/60) [94.0, 100.0] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 60 | scribe | 100.0% (60/60) [94.0, 100.0] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 60 | all | 96.7% (58/60) [88.6, 99.1] |
### natural
| scorer | TTS | category | n | family | pass rate |
|---|---|---|---:|---|---|
| v1 | piper | currency (INVALID as scored by v1, Amendment 12.1) | 56 | whisper | 50.0% (28/56) [37.3, 62.7] |
| v1 | piper | currency (INVALID as scored by v1, Amendment 12.1) | 56 | moonshine | 42.9% (24/56) [30.8, 55.9] |
| v1 | piper | currency (INVALID as scored by v1, Amendment 12.1) | 56 | scribe | 58.9% (33/56) [45.9, 70.8] |
| v1 | piper | currency (INVALID as scored by v1, Amendment 12.1) | 56 | all | 39.3% (22/56) [27.6, 52.4] |
| v1 | piper | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | whisper | 48.3% (28/58) [35.9, 60.8] |
| v1 | piper | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | moonshine | 44.8% (26/58) [32.7, 57.5] |
| v1 | piper | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | scribe | 51.7% (30/58) [39.2, 64.1] |
| v1 | piper | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | all | 37.9% (22/58) [26.6, 50.8] |
| v1 | piper | domain_terms | 35 | whisper | 97.1% (34/35) [85.5, 99.5] |
| v1 | piper | domain_terms | 35 | moonshine | 94.3% (33/35) [81.4, 98.4] |
| v1 | piper | domain_terms | 35 | scribe | 100.0% (35/35) [90.1, 100.0] |
| v1 | piper | domain_terms | 35 | all | 91.4% (32/35) [77.6, 97.0] |
| v1 | piper | names | 60 | whisper | 53.3% (32/60) [40.9, 65.4] |
| v1 | piper | names | 60 | moonshine | 53.3% (32/60) [40.9, 65.4] |
| v1 | piper | names | 60 | scribe | 83.3% (50/60) [72.0, 90.7] |
| v1 | piper | names | 60 | all | 48.3% (29/60) [36.2, 60.7] |
| v1 | piper | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | whisper | 22.0% (11/50) [12.8, 35.2] |
| v1 | piper | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | moonshine | 22.0% (11/50) [12.8, 35.2] |
| v1 | piper | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | scribe | 22.0% (11/50) [12.8, 35.2] |
| v1 | piper | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | all | 22.0% (11/50) [12.8, 35.2] |
| v1 | piper | phone_id_acronym | 50 | whisper | 0.0% (0/50) [0.0, 7.1] |
| v1 | piper | phone_id_acronym | 50 | moonshine | 0.0% (0/50) [0.0, 7.1] |
| v1 | piper | phone_id_acronym | 50 | scribe | 0.0% (0/50) [0.0, 7.1] |
| v1 | piper | phone_id_acronym | 50 | all | 0.0% (0/50) [0.0, 7.1] |
| v1 | qwen3-tts | currency (INVALID as scored by v1, Amendment 12.1) | 56 | whisper | 51.8% (29/56) [39.0, 64.3] |
| v1 | qwen3-tts | currency (INVALID as scored by v1, Amendment 12.1) | 56 | moonshine | 51.8% (29/56) [39.0, 64.3] |
| v1 | qwen3-tts | currency (INVALID as scored by v1, Amendment 12.1) | 56 | scribe | 73.2% (41/56) [60.4, 83.0] |
| v1 | qwen3-tts | currency (INVALID as scored by v1, Amendment 12.1) | 56 | all | 50.0% (28/56) [37.3, 62.7] |
| v1 | qwen3-tts | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | whisper | 48.3% (28/58) [35.9, 60.8] |
| v1 | qwen3-tts | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | moonshine | 36.2% (21/58) [25.1, 49.1] |
| v1 | qwen3-tts | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | scribe | 53.4% (31/58) [40.8, 65.7] |
| v1 | qwen3-tts | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | all | 34.5% (20/58) [23.6, 47.3] |
| v1 | qwen3-tts | domain_terms | 35 | whisper | 97.1% (34/35) [85.5, 99.5] |
| v1 | qwen3-tts | domain_terms | 35 | moonshine | 91.4% (32/35) [77.6, 97.0] |
| v1 | qwen3-tts | domain_terms | 35 | scribe | 100.0% (35/35) [90.1, 100.0] |
| v1 | qwen3-tts | domain_terms | 35 | all | 91.4% (32/35) [77.6, 97.0] |
| v1 | qwen3-tts | names | 60 | whisper | 70.0% (42/60) [57.5, 80.1] |
| v1 | qwen3-tts | names | 60 | moonshine | 80.0% (48/60) [68.2, 88.2] |
| v1 | qwen3-tts | names | 60 | scribe | 85.0% (51/60) [73.9, 91.9] |
| v1 | qwen3-tts | names | 60 | all | 65.0% (39/60) [52.4, 75.8] |
| v1 | qwen3-tts | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | whisper | 20.0% (10/50) [11.2, 33.0] |
| v1 | qwen3-tts | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | moonshine | 18.0% (9/50) [9.8, 30.8] |
| v1 | qwen3-tts | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | scribe | 20.0% (10/50) [11.2, 33.0] |
| v1 | qwen3-tts | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | all | 18.0% (9/50) [9.8, 30.8] |
| v1 | qwen3-tts | phone_id_acronym | 50 | whisper | 0.0% (0/50) [0.0, 7.1] |
| v1 | qwen3-tts | phone_id_acronym | 50 | moonshine | 0.0% (0/50) [0.0, 7.1] |
| v1 | qwen3-tts | phone_id_acronym | 50 | scribe | 0.0% (0/50) [0.0, 7.1] |
| v1 | qwen3-tts | phone_id_acronym | 50 | all | 0.0% (0/50) [0.0, 7.1] |
| v1 | elevenlabs | currency (INVALID as scored by v1, Amendment 12.1) | 56 | whisper | 62.5% (35/56) [49.4, 74.0] |
| v1 | elevenlabs | currency (INVALID as scored by v1, Amendment 12.1) | 56 | moonshine | 66.1% (37/56) [53.0, 77.1] |
| v1 | elevenlabs | currency (INVALID as scored by v1, Amendment 12.1) | 56 | scribe | 89.3% (50/56) [78.5, 95.0] |
| v1 | elevenlabs | currency (INVALID as scored by v1, Amendment 12.1) | 56 | all | 62.5% (35/56) [49.4, 74.0] |
| v1 | elevenlabs | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | whisper | 58.6% (34/58) [45.8, 70.4] |
| v1 | elevenlabs | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | moonshine | 58.6% (34/58) [45.8, 70.4] |
| v1 | elevenlabs | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | scribe | 58.6% (34/58) [45.8, 70.4] |
| v1 | elevenlabs | dates_times (INVALID as scored by v1, Amendment 12.1) | 58 | all | 58.6% (34/58) [45.8, 70.4] |
| v1 | elevenlabs | domain_terms | 35 | whisper | 100.0% (35/35) [90.1, 100.0] |
| v1 | elevenlabs | domain_terms | 35 | moonshine | 100.0% (35/35) [90.1, 100.0] |
| v1 | elevenlabs | domain_terms | 35 | scribe | 100.0% (35/35) [90.1, 100.0] |
| v1 | elevenlabs | domain_terms | 35 | all | 100.0% (35/35) [90.1, 100.0] |
| v1 | elevenlabs | names | 60 | whisper | 75.0% (45/60) [62.8, 84.2] |
| v1 | elevenlabs | names | 60 | moonshine | 75.0% (45/60) [62.8, 84.2] |
| v1 | elevenlabs | names | 60 | scribe | 90.0% (54/60) [79.9, 95.3] |
| v1 | elevenlabs | names | 60 | all | 71.7% (43/60) [59.2, 81.5] |
| v1 | elevenlabs | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | whisper | 22.0% (11/50) [12.8, 35.2] |
| v1 | elevenlabs | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | moonshine | 22.0% (11/50) [12.8, 35.2] |
| v1 | elevenlabs | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | scribe | 22.0% (11/50) [12.8, 35.2] |
| v1 | elevenlabs | numbers (INVALID as scored by v1, Amendment 12.1) | 50 | all | 22.0% (11/50) [12.8, 35.2] |
| v1 | elevenlabs | phone_id_acronym | 50 | whisper | 2.0% (1/50) [0.4, 10.5] |
| v1 | elevenlabs | phone_id_acronym | 50 | moonshine | 0.0% (0/50) [0.0, 7.1] |
| v1 | elevenlabs | phone_id_acronym | 50 | scribe | 0.0% (0/50) [0.0, 7.1] |
| v1 | elevenlabs | phone_id_acronym | 50 | all | 0.0% (0/50) [0.0, 7.1] |
| v2 (secondary) | piper | currency | 56 | whisper | 85.7% (48/56) [74.3, 92.6] |
| v2 (secondary) | piper | currency | 56 | moonshine | 85.7% (48/56) [74.3, 92.6] |
| v2 (secondary) | piper | currency | 56 | scribe | 91.1% (51/56) [80.7, 96.1] |
| v2 (secondary) | piper | currency | 56 | all | 78.6% (44/56) [66.2, 87.3] |
| v2 (secondary) | piper | dates_times | 58 | whisper | 96.6% (56/58) [88.3, 99.0] |
| v2 (secondary) | piper | dates_times | 58 | moonshine | 96.6% (56/58) [88.3, 99.0] |
| v2 (secondary) | piper | dates_times | 58 | scribe | 100.0% (58/58) [93.8, 100.0] |
| v2 (secondary) | piper | dates_times | 58 | all | 94.8% (55/58) [85.9, 98.2] |
| v2 (secondary) | piper | domain_terms | 35 | whisper | 97.1% (34/35) [85.5, 99.5] |
| v2 (secondary) | piper | domain_terms | 35 | moonshine | 94.3% (33/35) [81.4, 98.4] |
| v2 (secondary) | piper | domain_terms | 35 | scribe | 100.0% (35/35) [90.1, 100.0] |
| v2 (secondary) | piper | domain_terms | 35 | all | 91.4% (32/35) [77.6, 97.0] |
| v2 (secondary) | piper | names | 60 | whisper | 53.3% (32/60) [40.9, 65.4] |
| v2 (secondary) | piper | names | 60 | moonshine | 53.3% (32/60) [40.9, 65.4] |
| v2 (secondary) | piper | names | 60 | scribe | 83.3% (50/60) [72.0, 90.7] |
| v2 (secondary) | piper | names | 60 | all | 48.3% (29/60) [36.2, 60.7] |
| v2 (secondary) | piper | numbers | 50 | whisper | 96.0% (48/50) [86.5, 98.9] |
| v2 (secondary) | piper | numbers | 50 | moonshine | 94.0% (47/50) [83.8, 97.9] |
| v2 (secondary) | piper | numbers | 50 | scribe | 96.0% (48/50) [86.5, 98.9] |
| v2 (secondary) | piper | numbers | 50 | all | 92.0% (46/50) [81.2, 96.8] |
| v2 (secondary) | piper | phone_id_acronym | 50 | whisper | 52.0% (26/50) [38.5, 65.2] |
| v2 (secondary) | piper | phone_id_acronym | 50 | moonshine | 48.0% (24/50) [34.8, 61.5] |
| v2 (secondary) | piper | phone_id_acronym | 50 | scribe | 84.0% (42/50) [71.5, 91.7] |
| v2 (secondary) | piper | phone_id_acronym | 50 | all | 38.0% (19/50) [25.9, 51.8] |
| v2 (secondary) | qwen3-tts | currency | 56 | whisper | 78.6% (44/56) [66.2, 87.3] |
| v2 (secondary) | qwen3-tts | currency | 56 | moonshine | 76.8% (43/56) [64.2, 85.9] |
| v2 (secondary) | qwen3-tts | currency | 56 | scribe | 80.4% (45/56) [68.2, 88.7] |
| v2 (secondary) | qwen3-tts | currency | 56 | all | 76.8% (43/56) [64.2, 85.9] |
| v2 (secondary) | qwen3-tts | dates_times | 58 | whisper | 91.4% (53/58) [81.4, 96.3] |
| v2 (secondary) | qwen3-tts | dates_times | 58 | moonshine | 84.5% (49/58) [73.1, 91.6] |
| v2 (secondary) | qwen3-tts | dates_times | 58 | scribe | 94.8% (55/58) [85.9, 98.2] |
| v2 (secondary) | qwen3-tts | dates_times | 58 | all | 82.8% (48/58) [71.1, 90.4] |
| v2 (secondary) | qwen3-tts | domain_terms | 35 | whisper | 97.1% (34/35) [85.5, 99.5] |
| v2 (secondary) | qwen3-tts | domain_terms | 35 | moonshine | 91.4% (32/35) [77.6, 97.0] |
| v2 (secondary) | qwen3-tts | domain_terms | 35 | scribe | 100.0% (35/35) [90.1, 100.0] |
| v2 (secondary) | qwen3-tts | domain_terms | 35 | all | 91.4% (32/35) [77.6, 97.0] |
| v2 (secondary) | qwen3-tts | names | 60 | whisper | 70.0% (42/60) [57.5, 80.1] |
| v2 (secondary) | qwen3-tts | names | 60 | moonshine | 80.0% (48/60) [68.2, 88.2] |
| v2 (secondary) | qwen3-tts | names | 60 | scribe | 85.0% (51/60) [73.9, 91.9] |
| v2 (secondary) | qwen3-tts | names | 60 | all | 65.0% (39/60) [52.4, 75.8] |
| v2 (secondary) | qwen3-tts | numbers | 50 | whisper | 96.0% (48/50) [86.5, 98.9] |
| v2 (secondary) | qwen3-tts | numbers | 50 | moonshine | 96.0% (48/50) [86.5, 98.9] |
| v2 (secondary) | qwen3-tts | numbers | 50 | scribe | 94.0% (47/50) [83.8, 97.9] |
| v2 (secondary) | qwen3-tts | numbers | 50 | all | 94.0% (47/50) [83.8, 97.9] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 50 | whisper | 60.0% (30/50) [46.2, 72.4] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 50 | moonshine | 64.0% (32/50) [50.1, 75.9] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 50 | scribe | 80.0% (40/50) [67.0, 88.8] |
| v2 (secondary) | qwen3-tts | phone_id_acronym | 50 | all | 56.0% (28/50) [42.3, 68.8] |
| v2 (secondary) | elevenlabs | currency | 56 | whisper | 98.2% (55/56) [90.6, 99.7] |
| v2 (secondary) | elevenlabs | currency | 56 | moonshine | 98.2% (55/56) [90.6, 99.7] |
| v2 (secondary) | elevenlabs | currency | 56 | scribe | 98.2% (55/56) [90.6, 99.7] |
| v2 (secondary) | elevenlabs | currency | 56 | all | 98.2% (55/56) [90.6, 99.7] |
| v2 (secondary) | elevenlabs | dates_times | 58 | whisper | 100.0% (58/58) [93.8, 100.0] |
| v2 (secondary) | elevenlabs | dates_times | 58 | moonshine | 100.0% (58/58) [93.8, 100.0] |
| v2 (secondary) | elevenlabs | dates_times | 58 | scribe | 100.0% (58/58) [93.8, 100.0] |
| v2 (secondary) | elevenlabs | dates_times | 58 | all | 100.0% (58/58) [93.8, 100.0] |
| v2 (secondary) | elevenlabs | domain_terms | 35 | whisper | 100.0% (35/35) [90.1, 100.0] |
| v2 (secondary) | elevenlabs | domain_terms | 35 | moonshine | 100.0% (35/35) [90.1, 100.0] |
| v2 (secondary) | elevenlabs | domain_terms | 35 | scribe | 100.0% (35/35) [90.1, 100.0] |
| v2 (secondary) | elevenlabs | domain_terms | 35 | all | 100.0% (35/35) [90.1, 100.0] |
| v2 (secondary) | elevenlabs | names | 60 | whisper | 75.0% (45/60) [62.8, 84.2] |
| v2 (secondary) | elevenlabs | names | 60 | moonshine | 75.0% (45/60) [62.8, 84.2] |
| v2 (secondary) | elevenlabs | names | 60 | scribe | 90.0% (54/60) [79.9, 95.3] |
| v2 (secondary) | elevenlabs | names | 60 | all | 71.7% (43/60) [59.2, 81.5] |
| v2 (secondary) | elevenlabs | numbers | 50 | whisper | 98.0% (49/50) [89.5, 99.6] |
| v2 (secondary) | elevenlabs | numbers | 50 | moonshine | 96.0% (48/50) [86.5, 98.9] |
| v2 (secondary) | elevenlabs | numbers | 50 | scribe | 98.0% (49/50) [89.5, 99.6] |
| v2 (secondary) | elevenlabs | numbers | 50 | all | 96.0% (48/50) [86.5, 98.9] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 50 | whisper | 90.0% (45/50) [78.6, 95.7] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 50 | moonshine | 66.0% (33/50) [52.2, 77.6] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 50 | scribe | 98.0% (49/50) [89.5, 99.6] |
| v2 (secondary) | elevenlabs | phone_id_acronym | 50 | all | 66.0% (33/50) [52.2, 77.6] |

## 3. Attribution under three families and two families
### test
| scorer | panel | TTS | category | n | TTS-attributed | recognizer-attributed | clean |
|---|---|---|---|---:|---:|---:|---:|
| v1 | three families | piper | currency | 60 | 16 | 16 | 28 |
| v1 | three families | piper | dates_times | 60 | 22 | 15 | 23 |
| v1 | three families | piper | domain_terms | 60 | 13 | 29 | 18 |
| v1 | three families | piper | names | 60 | 28 | 18 | 14 |
| v1 | three families | piper | numbers | 60 | 0 | 17 | 43 |
| v1 | three families | piper | phone_id_acronym | 60 | 43 | 16 | 1 |
| v1 | three families | qwen3-tts | currency | 60 | 53 | 3 | 4 |
| v1 | three families | qwen3-tts | dates_times | 60 | 26 | 14 | 20 |
| v1 | three families | qwen3-tts | domain_terms | 60 | 7 | 32 | 21 |
| v1 | three families | qwen3-tts | names | 60 | 18 | 25 | 17 |
| v1 | three families | qwen3-tts | numbers | 60 | 20 | 18 | 22 |
| v1 | three families | qwen3-tts | phone_id_acronym | 60 | 56 | 3 | 1 |
| v1 | three families | elevenlabs | currency | 60 | 15 | 18 | 27 |
| v1 | three families | elevenlabs | dates_times | 60 | 12 | 22 | 26 |
| v1 | three families | elevenlabs | domain_terms | 60 | 2 | 31 | 27 |
| v1 | three families | elevenlabs | names | 60 | 12 | 25 | 23 |
| v1 | three families | elevenlabs | numbers | 60 | 0 | 4 | 56 |
| v1 | three families | elevenlabs | phone_id_acronym | 60 | 37 | 6 | 17 |
| v1 | two families, comparable to phase 1 | piper | currency | 60 | 25 | 7 | 28 |
| v1 | two families, comparable to phase 1 | piper | dates_times | 60 | 26 | 11 | 23 |
| v1 | two families, comparable to phase 1 | piper | domain_terms | 60 | 33 | 8 | 19 |
| v1 | two families, comparable to phase 1 | piper | names | 60 | 37 | 9 | 14 |
| v1 | two families, comparable to phase 1 | piper | numbers | 60 | 0 | 12 | 48 |
| v1 | two families, comparable to phase 1 | piper | phone_id_acronym | 60 | 51 | 8 | 1 |
| v1 | two families, comparable to phase 1 | qwen3-tts | currency | 60 | 54 | 2 | 4 |
| v1 | two families, comparable to phase 1 | qwen3-tts | dates_times | 60 | 29 | 11 | 20 |
| v1 | two families, comparable to phase 1 | qwen3-tts | domain_terms | 60 | 23 | 16 | 21 |
| v1 | two families, comparable to phase 1 | qwen3-tts | names | 60 | 36 | 6 | 18 |
| v1 | two families, comparable to phase 1 | qwen3-tts | numbers | 60 | 23 | 7 | 30 |
| v1 | two families, comparable to phase 1 | qwen3-tts | phone_id_acronym | 60 | 59 | 0 | 1 |
| v1 | two families, comparable to phase 1 | elevenlabs | currency | 60 | 19 | 14 | 27 |
| v1 | two families, comparable to phase 1 | elevenlabs | dates_times | 60 | 18 | 16 | 26 |
| v1 | two families, comparable to phase 1 | elevenlabs | domain_terms | 60 | 16 | 17 | 27 |
| v1 | two families, comparable to phase 1 | elevenlabs | names | 60 | 30 | 7 | 23 |
| v1 | two families, comparable to phase 1 | elevenlabs | numbers | 60 | 0 | 3 | 57 |
| v1 | two families, comparable to phase 1 | elevenlabs | phone_id_acronym | 60 | 37 | 4 | 19 |
| v2 (secondary) | three families | piper | currency | 60 | 16 | 15 | 29 |
| v2 (secondary) | three families | piper | dates_times | 60 | 0 | 18 | 42 |
| v2 (secondary) | three families | piper | domain_terms | 60 | 13 | 29 | 18 |
| v2 (secondary) | three families | piper | names | 60 | 28 | 18 | 14 |
| v2 (secondary) | three families | piper | numbers | 60 | 2 | 27 | 31 |
| v2 (secondary) | three families | piper | phone_id_acronym | 60 | 9 | 25 | 26 |
| v2 (secondary) | three families | qwen3-tts | currency | 60 | 53 | 3 | 4 |
| v2 (secondary) | three families | qwen3-tts | dates_times | 60 | 6 | 16 | 38 |
| v2 (secondary) | three families | qwen3-tts | domain_terms | 60 | 7 | 32 | 21 |
| v2 (secondary) | three families | qwen3-tts | names | 60 | 18 | 25 | 17 |
| v2 (secondary) | three families | qwen3-tts | numbers | 60 | 20 | 18 | 22 |
| v2 (secondary) | three families | qwen3-tts | phone_id_acronym | 60 | 23 | 3 | 34 |
| v2 (secondary) | three families | elevenlabs | currency | 60 | 15 | 18 | 27 |
| v2 (secondary) | three families | elevenlabs | dates_times | 60 | 11 | 7 | 42 |
| v2 (secondary) | three families | elevenlabs | domain_terms | 60 | 2 | 31 | 27 |
| v2 (secondary) | three families | elevenlabs | names | 60 | 12 | 25 | 23 |
| v2 (secondary) | three families | elevenlabs | numbers | 60 | 1 | 17 | 42 |
| v2 (secondary) | three families | elevenlabs | phone_id_acronym | 60 | 0 | 2 | 58 |
| v2 (secondary) | two families, comparable to phase 1 | piper | currency | 60 | 23 | 8 | 29 |
| v2 (secondary) | two families, comparable to phase 1 | piper | dates_times | 60 | 1 | 17 | 42 |
| v2 (secondary) | two families, comparable to phase 1 | piper | domain_terms | 60 | 33 | 8 | 19 |
| v2 (secondary) | two families, comparable to phase 1 | piper | names | 60 | 37 | 9 | 14 |
| v2 (secondary) | two families, comparable to phase 1 | piper | numbers | 60 | 2 | 12 | 46 |
| v2 (secondary) | two families, comparable to phase 1 | piper | phone_id_acronym | 60 | 22 | 11 | 27 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | currency | 60 | 54 | 2 | 4 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | dates_times | 60 | 12 | 10 | 38 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | domain_terms | 60 | 23 | 16 | 21 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | names | 60 | 36 | 6 | 18 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | numbers | 60 | 23 | 7 | 30 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | phone_id_acronym | 60 | 25 | 0 | 35 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | currency | 60 | 19 | 14 | 27 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | dates_times | 60 | 11 | 7 | 42 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | domain_terms | 60 | 16 | 17 | 27 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | names | 60 | 30 | 7 | 23 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | numbers | 60 | 1 | 3 | 56 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | phone_id_acronym | 60 | 0 | 2 | 58 |
### natural
| scorer | panel | TTS | category | n | TTS-attributed | recognizer-attributed | clean |
|---|---|---|---|---:|---:|---:|---:|
| v1 | three families | piper | currency (INVALID as scored by v1) | 56 | 22 | 12 | 22 |
| v1 | three families | piper | dates_times (INVALID as scored by v1) | 58 | 26 | 10 | 22 |
| v1 | three families | piper | domain_terms | 35 | 0 | 3 | 32 |
| v1 | three families | piper | names | 60 | 10 | 21 | 29 |
| v1 | three families | piper | numbers (INVALID as scored by v1) | 50 | 39 | 0 | 11 |
| v1 | three families | piper | phone_id_acronym | 50 | 50 | 0 | 0 |
| v1 | three families | qwen3-tts | currency (INVALID as scored by v1) | 56 | 15 | 13 | 28 |
| v1 | three families | qwen3-tts | dates_times (INVALID as scored by v1) | 58 | 26 | 12 | 20 |
| v1 | three families | qwen3-tts | domain_terms | 35 | 0 | 3 | 32 |
| v1 | three families | qwen3-tts | names | 60 | 6 | 15 | 39 |
| v1 | three families | qwen3-tts | numbers (INVALID as scored by v1) | 50 | 40 | 1 | 9 |
| v1 | three families | qwen3-tts | phone_id_acronym | 50 | 50 | 0 | 0 |
| v1 | three families | elevenlabs | currency (INVALID as scored by v1) | 56 | 6 | 15 | 35 |
| v1 | three families | elevenlabs | dates_times (INVALID as scored by v1) | 58 | 24 | 0 | 34 |
| v1 | three families | elevenlabs | domain_terms | 35 | 0 | 0 | 35 |
| v1 | three families | elevenlabs | names | 60 | 6 | 11 | 43 |
| v1 | three families | elevenlabs | numbers (INVALID as scored by v1) | 50 | 39 | 0 | 11 |
| v1 | three families | elevenlabs | phone_id_acronym | 50 | 49 | 1 | 0 |
| v1 | two families, comparable to phase 1 | piper | currency (INVALID as scored by v1) | 56 | 26 | 8 | 22 |
| v1 | two families, comparable to phase 1 | piper | dates_times (INVALID as scored by v1) | 58 | 26 | 10 | 22 |
| v1 | two families, comparable to phase 1 | piper | domain_terms | 35 | 0 | 3 | 32 |
| v1 | two families, comparable to phase 1 | piper | names | 60 | 25 | 6 | 29 |
| v1 | two families, comparable to phase 1 | piper | numbers (INVALID as scored by v1) | 50 | 39 | 0 | 11 |
| v1 | two families, comparable to phase 1 | piper | phone_id_acronym | 50 | 50 | 0 | 0 |
| v1 | two families, comparable to phase 1 | qwen3-tts | currency (INVALID as scored by v1) | 56 | 26 | 2 | 28 |
| v1 | two families, comparable to phase 1 | qwen3-tts | dates_times (INVALID as scored by v1) | 58 | 29 | 9 | 20 |
| v1 | two families, comparable to phase 1 | qwen3-tts | domain_terms | 35 | 1 | 2 | 32 |
| v1 | two families, comparable to phase 1 | qwen3-tts | names | 60 | 11 | 8 | 41 |
| v1 | two families, comparable to phase 1 | qwen3-tts | numbers (INVALID as scored by v1) | 50 | 40 | 1 | 9 |
| v1 | two families, comparable to phase 1 | qwen3-tts | phone_id_acronym | 50 | 50 | 0 | 0 |
| v1 | two families, comparable to phase 1 | elevenlabs | currency (INVALID as scored by v1) | 56 | 19 | 2 | 35 |
| v1 | two families, comparable to phase 1 | elevenlabs | dates_times (INVALID as scored by v1) | 58 | 24 | 0 | 34 |
| v1 | two families, comparable to phase 1 | elevenlabs | domain_terms | 35 | 0 | 0 | 35 |
| v1 | two families, comparable to phase 1 | elevenlabs | names | 60 | 13 | 4 | 43 |
| v1 | two families, comparable to phase 1 | elevenlabs | numbers (INVALID as scored by v1) | 50 | 39 | 0 | 11 |
| v1 | two families, comparable to phase 1 | elevenlabs | phone_id_acronym | 50 | 49 | 1 | 0 |
| v2 (secondary) | three families | piper | currency | 56 | 4 | 8 | 44 |
| v2 (secondary) | three families | piper | dates_times | 58 | 0 | 3 | 55 |
| v2 (secondary) | three families | piper | domain_terms | 35 | 0 | 3 | 32 |
| v2 (secondary) | three families | piper | names | 60 | 10 | 21 | 29 |
| v2 (secondary) | three families | piper | numbers | 50 | 1 | 3 | 46 |
| v2 (secondary) | three families | piper | phone_id_acronym | 50 | 6 | 25 | 19 |
| v2 (secondary) | three families | qwen3-tts | currency | 56 | 11 | 2 | 43 |
| v2 (secondary) | three families | qwen3-tts | dates_times | 58 | 1 | 9 | 48 |
| v2 (secondary) | three families | qwen3-tts | domain_terms | 35 | 0 | 3 | 32 |
| v2 (secondary) | three families | qwen3-tts | names | 60 | 6 | 15 | 39 |
| v2 (secondary) | three families | qwen3-tts | numbers | 50 | 2 | 1 | 47 |
| v2 (secondary) | three families | qwen3-tts | phone_id_acronym | 50 | 9 | 13 | 28 |
| v2 (secondary) | three families | elevenlabs | currency | 56 | 1 | 0 | 55 |
| v2 (secondary) | three families | elevenlabs | dates_times | 58 | 0 | 0 | 58 |
| v2 (secondary) | three families | elevenlabs | domain_terms | 35 | 0 | 0 | 35 |
| v2 (secondary) | three families | elevenlabs | names | 60 | 6 | 11 | 43 |
| v2 (secondary) | three families | elevenlabs | numbers | 50 | 0 | 2 | 48 |
| v2 (secondary) | three families | elevenlabs | phone_id_acronym | 50 | 1 | 16 | 33 |
| v2 (secondary) | two families, comparable to phase 1 | piper | currency | 56 | 5 | 6 | 45 |
| v2 (secondary) | two families, comparable to phase 1 | piper | dates_times | 58 | 1 | 2 | 55 |
| v2 (secondary) | two families, comparable to phase 1 | piper | domain_terms | 35 | 0 | 3 | 32 |
| v2 (secondary) | two families, comparable to phase 1 | piper | names | 60 | 25 | 6 | 29 |
| v2 (secondary) | two families, comparable to phase 1 | piper | numbers | 50 | 2 | 1 | 47 |
| v2 (secondary) | two families, comparable to phase 1 | piper | phone_id_acronym | 50 | 19 | 12 | 19 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | currency | 56 | 12 | 1 | 43 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | dates_times | 58 | 4 | 6 | 48 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | domain_terms | 35 | 1 | 2 | 32 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | names | 60 | 11 | 8 | 41 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | numbers | 50 | 2 | 0 | 48 |
| v2 (secondary) | two families, comparable to phase 1 | qwen3-tts | phone_id_acronym | 50 | 17 | 4 | 29 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | currency | 56 | 1 | 0 | 55 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | dates_times | 58 | 0 | 0 | 58 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | domain_terms | 35 | 0 | 0 | 35 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | names | 60 | 13 | 4 | 43 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | numbers | 50 | 1 | 1 | 48 |
| v2 (secondary) | two families, comparable to phase 1 | elevenlabs | phone_id_acronym | 50 | 5 | 12 | 33 |

## 4. Preregistered secondary H1 criteria (five primary categories)
Criteria: (a) at least one category has TTS-fault share >=60% of attributed failures; (b) at least one has recognizer-fault share >=60%; (c) unattributed share <50% of all failures. Unit: TTS x item, all three TTS pooled. Categories with fewer than 20 failures are descriptive only.
| scorer | split | criterion (a) | criterion (b) | unattributed / failures | criterion (c) |
|---|---|---|---|---|---|
| v1 | test | yes: currency (n=121) | yes: domain_terms (n=114), numbers (n=59) | 0/531 = 0.0% | yes |
| v1 (INVALID as scored) | natural | yes: numbers (n=119), dates_times (n=98) | yes: names (n=69), domain_terms (n=6; descriptive only) | 0/375 = 0.0% | yes |
| v2 (secondary) | test | yes: currency (n=120) | yes: domain_terms (n=114), numbers (n=85), dates_times (n=58) | 0/503 = 0.0% | yes |
| v2 (secondary) | natural | yes: currency (n=26) | yes: names (n=69), domain_terms (n=6; descriptive only), numbers (n=9; descriptive only), dates_times (n=13; descriptive only) | 0/123 = 0.0% | yes |
Under the family rule every failure is TTS- or recognizer-attributed, so unattributed is zero by construction and criterion (c) holds trivially; it is reported because PREREG requests it.

## 5. Effect of adding Scribe on attribution
Descriptive. Attribution is relative to the recognizer panel. A recognizer can pass a mispronounced word through its language prior, so a move does not prove the TTS was right.
### test, v1
| TTS | category | two-family TTS-attributed | three-family TTS-attributed | moved TTS -> recognizer |
|---|---|---:|---:|---:|
| piper | currency | 25 | 16 | 9 |
| piper | dates_times | 26 | 22 | 4 |
| piper | domain_terms | 33 | 13 | 20 |
| piper | names | 37 | 28 | 9 |
| piper | numbers | 0 | 0 | 0 |
| piper | phone_id_acronym | 51 | 43 | 8 |
| qwen3-tts | currency | 54 | 53 | 1 |
| qwen3-tts | dates_times | 29 | 26 | 3 |
| qwen3-tts | domain_terms | 23 | 7 | 16 |
| qwen3-tts | names | 36 | 18 | 18 |
| qwen3-tts | numbers | 23 | 20 | 3 |
| qwen3-tts | phone_id_acronym | 59 | 56 | 3 |
| elevenlabs | currency | 19 | 15 | 4 |
| elevenlabs | dates_times | 18 | 12 | 6 |
| elevenlabs | domain_terms | 16 | 2 | 14 |
| elevenlabs | names | 30 | 12 | 18 |
| elevenlabs | numbers | 0 | 0 | 0 |
| elevenlabs | phone_id_acronym | 37 | 37 | 0 |
### natural, v1
| TTS | category | two-family TTS-attributed | three-family TTS-attributed | moved TTS -> recognizer |
|---|---|---:|---:|---:|
| piper | currency | 26 | 22 | 4 |
| piper | dates_times | 26 | 26 | 0 |
| piper | domain_terms | 0 | 0 | 0 |
| piper | names | 25 | 10 | 15 |
| piper | numbers | 39 | 39 | 0 |
| piper | phone_id_acronym | 50 | 50 | 0 |
| qwen3-tts | currency | 26 | 15 | 11 |
| qwen3-tts | dates_times | 29 | 26 | 3 |
| qwen3-tts | domain_terms | 1 | 0 | 1 |
| qwen3-tts | names | 11 | 6 | 5 |
| qwen3-tts | numbers | 40 | 40 | 0 |
| qwen3-tts | phone_id_acronym | 50 | 50 | 0 |
| elevenlabs | currency | 19 | 6 | 13 |
| elevenlabs | dates_times | 24 | 24 | 0 |
| elevenlabs | domain_terms | 0 | 0 | 0 |
| elevenlabs | names | 13 | 6 | 7 |
| elevenlabs | numbers | 39 | 39 | 0 |
| elevenlabs | phone_id_acronym | 49 | 49 | 0 |

## 6. Exploratory system comparison (not preregistered)
No system comparison was preregistered, and there is one voice per system. Clean means all three recognizer families pass under v2. Differences use a paired item bootstrap within each of the five primary categories, 10,000 resamples, seed 20261209; all TTS outcomes for an item move together.
### test
| TTS | v2 clean rate, five primary categories |
|---|---|
| piper | 44.7% (134/300) [39.1, 50.3] |
| qwen3-tts | 34.0% (102/300) [28.9, 39.5] |
| elevenlabs | 53.7% (161/300) [48.0, 59.2] |
- ElevenLabs minus piper: 9.0 percentage points; paired bootstrap 95% CI [3.3, 14.7].
- ElevenLabs minus qwen3-tts: 19.7 percentage points; paired bootstrap 95% CI [13.7, 25.7].
### natural
| TTS | v2 clean rate, five primary categories |
|---|---|
| piper | 79.5% (206/259) [74.2, 84.0] |
| qwen3-tts | 80.7% (209/259) [75.5, 85.0] |
| elevenlabs | 92.3% (239/259) [88.4, 94.9] |
- ElevenLabs minus piper: 12.7 percentage points; paired bootstrap 95% CI [8.5, 17.0].
- ElevenLabs minus qwen3-tts: 11.6 percentage points; paired bootstrap 95% CI [7.3, 16.2].

## 7. Limitations
- Claude adjudicated audits; labels are not blind and not human.
- TTS-attributed means every recognizer family failed and can reflect a shared recognizer weakness. Five adapters plus whisper-small form one family; Moonshine and Scribe are the other families.
- There is one voice per TTS. Piper uses its single voice; Qwen3-TTS uses one LibriTTS-R reference clip; ElevenLabs uses one voice (Roger) chosen by a preregistered rule.
- Piper is unseeded. Qwen3-TTS uses the registered seed. Eleven v4 is not exactly deterministic despite the supplied seed.
- Natural v1 numbers, dates_times, currency, and natural v1 H1 are invalid as scored. phone_id_acronym is invalid under v1 and excluded from primary H1.
- v1 has audited false passes and false fails. v2 is secondary and has known false-fail patterns; its development cases informed design choices.
- The dev split informed scorer design; no H1 rule changed from dev results.
- Ambiguous 3-4 digit time windows remain a limitation.
- CosyVoice2 is excluded after its registered smoke failure; Deepgram is excluded by terms.
- v2 cases come from Wikipedia text rather than spoken audio and are construction-labelled, not human-rated.
- ElevenLabs audio was deleted after decoding, so no listening check is possible.
- Amendment 16 was derived from a non-blind, model-labelled dev audit and is exploratory.
- Scribe can normalize ordinals and number formatting differently from the written target; a lost ordinal suffix remains a failure, and number formatting can affect scorer windows.

## 8. Amendment log
- Amendment 15 (2026-12-15, before any phase 1b paid API call or data): added Eleven v4/Roger and Scribe v3, the sanity gate, three-family attribution, costs, caching, and deletion rules. Committed in `195963a`.
- Amendment 16 (2026-12-15, after the phase 1b dev audit, before test and natural): froze both scorers and preregistered three transcript-only exploratory rewrites. Committed alone in `fda048c`.

## 9. Reproduce
`scripts/phase1b_summary.py` reads only committed result files: `results/phase1b/summary_metrics.json`, `test_report.txt`, and `natural_report.txt`. It does not read `data/heldout/`.

Regenerate the committed transcript-free aggregate from the committed Phase 1 and Phase 1b text recognitions and manifests, then regenerate this document:

```bash
python -X utf8 scripts/phase1b_metrics.py --test-raw results/raw/phase1b_test --natural-raw results/raw/phase1b_natural --out results/phase1b/summary_metrics.json
python -X utf8 scripts/phase1b_summary.py
```
`phase1b_metrics.py` also reads the committed Phase 1 text inputs in `results/raw/phase1_test/` and `results/raw/phase1_natural/`, plus the frozen held-out item files needed to rescore transcripts. Raw audio was deleted after every decode was stored. Tests: `python -X utf8 -m pytest -q` with `PYTHONPATH=src`.
