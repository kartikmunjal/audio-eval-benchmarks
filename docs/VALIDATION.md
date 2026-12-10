# Normalizer validation record

Validation cases were drafted by Codex and independently verified by Claude. They were not verified by a human. Expected-fail cases are included. Agreement compares scorer pass/fail with `expected_pass`; expected-pass value cases must also agree with `proposed_value` under the preregistered category rules. A scorer pass on an expected-fail case counts as two errors.

## Round 1

The round 1 file contains 272 cases. The validator used 219 checked, non-excluded cases and excluded 53 cases. Excluded pronunciation respellings were not plausible ASR text because recognizers emit orthographic words. Four phone, ID, or acronym pronunciation respellings were excluded for the same reason. One additional phone/ID hybrid was excluded because its mixed form had no single correct reading.

| category | usable | expected pass | expected fail | excluded and reason | agreement | false passes | false fails |
|---|---:|---:|---:|---|---:|---:|---:|
| currency | 43 | 34 | 9 | 0 | 62.79% | 0 | 16 |
| dates_times | 43 | 31 | 12 | 0 | 88.37% | 0 | 5 |
| domain_terms | 25 | 15 | 10 | 24 pronunciation respellings | 100.00% | 0 | 0 |
| names | 27 | 15 | 12 | 24 pronunciation respellings | 100.00% | 0 | 0 |
| numbers | 42 | 33 | 9 | 0 | 97.62% | 0 | 1 |
| phone_id_acronym | 39 | 30 | 9 | 4 pronunciation respellings; 1 ambiguous hybrid | 87.18% | 0 | 4 |
| pooled | 219 | 158 | 61 | 53 | 87.67% | 0 | 26 |

The validator also counted one expected-pass phone case as a disagreement because its parsed ten-digit number omitted `+1`, which the preregistered rules allow. This was a validator value-equivalence error, not a scorer false fail. Round 1 had 27 total disagreements and failed its gate.

The round 1 scorer root causes were: currency parsing stopped at isolated digits in mixed digit and word amounts; currency parsing ignored numeric minor units after the major unit; date parsing selected a year digit as the day and missed numeric ordinal days before month names; time parsing missed dotted `p.m.` and compact four-digit 24-hour times; decimal numbers with scale words returned only their mantissa; spoken IDs with separated letter and number groups were not parsed; and phone value comparison did not consistently allow an omitted `+1` while requiring exact extensions.

## Round 2

The round 2 file contains 254 cases. The validator used 238 checked, non-excluded cases and excluded 16. The eight excluded name cases and eight excluded domain-term cases were synthetic last-letter corruptions judged implausible and too easy to reject.

| category | usable | expected pass | expected fail | excluded and reason | agreement | false passes | false fails |
|---|---:|---:|---:|---|---:|---:|---:|
| currency | 43 | 27 | 16 | 0 | 100.00% | 0 | 0 |
| dates_times | 42 | 27 | 15 | 0 | 100.00% | 0 | 0 |
| domain_terms | 35 | 26 | 9 | 8 synthetic corruptions | 100.00% | 0 | 0 |
| names | 37 | 27 | 10 | 8 synthetic corruptions | 100.00% | 0 | 0 |
| numbers | 38 | 24 | 14 | 0 | 100.00% | 0 | 0 |
| phone_id_acronym | 43 | 28 | 15 | 0 | 100.00% | 0 | 0 |
| pooled | 238 | 159 | 79 | 16 | 100.00% | 0 | 0 |

Both rounds were model-verified, not human-verified. The agreement results describe the checked cases only, excluding the listed examples.
