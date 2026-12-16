# Phase 1b results

Phase 1b added ElevenLabs eleven_v4 (Roger) and Scribe v3. Both held-out splits ran once with v1 primary and v2 secondary. Test: H1 FAIL: worst=currency,names; share=0.5047 (1679/3327); 95% CI [0.4817,0.5427]; one-sided p=0.2684; failures=names:834;domain_terms:605;numbers:275;dates_times:768;currency:845. Natural: H1 PASS: worst=numbers,dates_times; share=0.6083 (1615/2655); 95% CI [0.5674,0.6629]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:945;dates_times:670;currency:570.

## Summary
### test
- Run: 360 items, 360 ElevenLabs clips, 3566 new recognitions, 0 API errors, 0 retries, $1.2676.
- v1 primary: H1 FAIL: worst=currency,names; share=0.5047 (1679/3327); 95% CI [0.4817,0.5427]; one-sided p=0.2684; failures=names:834;domain_terms:605;numbers:275;dates_times:768;currency:845
- v2 secondary: H1 PASS: worst=names,currency; share=0.5673 (1665/2935); 95% CI [0.5262,0.6086]; one-sided p=0.0004; failures=names:834;domain_terms:605;numbers:327;dates_times:338;currency:831
- Amendment 16 v1: H1 FAIL: worst=names,currency; share=0.5025 (1617/3218); 95% CI [0.4770,0.5427]; one-sided p=0.3514; failures=names:834;domain_terms:605;numbers:275;dates_times:721;currency:783
- Amendment 16 v2: H1 PASS: worst=names,currency; share=0.5672 (1603/2826); 95% CI [0.5247,0.6106]; one-sided p=0.0005; failures=names:834;domain_terms:605;numbers:327;dates_times:291;currency:769

### natural
- Run: 309 items, 309 ElevenLabs clips, 3089 new recognitions, 0 API errors, 0 retries, $3.7641.
- v1 primary: H1 PASS: worst=numbers,dates_times; share=0.6083 (1615/2655); 95% CI [0.5674,0.6629]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:945;dates_times:670;currency:570
- v2 secondary: H1 PASS: worst=names,currency; share=0.8349 (612/733); 95% CI [0.7616,0.8995]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:44;dates_times:54;currency:165
- Amendment 16 v1: H1 PASS: worst=numbers,dates_times; share=0.6083 (1615/2655); 95% CI [0.5674,0.6629]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:945;dates_times:670;currency:570
- Amendment 16 v2: H1 PASS: worst=names,currency; share=0.8349 (612/733); 95% CI [0.7616,0.8995]; one-sided p=0.0000; failures=names:447;domain_terms:23;numbers:44;dates_times:54;currency:165

## Attribution
Three-family attribution is in each split report. Each report also gives Whisper+Moonshine-only attribution labelled “two-family, comparable to phase 1”.

## Limitations
The limitations in Amendment 16 apply: transcript rewrites are exploratory and dev-derived; v1 remains primary and frozen; v2 remains secondary and frozen; a lost ordinal suffix fails; no listening adjudication was possible after audio deletion. One ElevenLabs voice and model limits generalization. phone_id_acronym is not part of primary H1.
