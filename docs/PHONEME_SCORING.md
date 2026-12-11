# Phoneme scoring

## Frozen phone folding table

The initial scoring inventory is `phone_fold_v1.json` (version **1.0.0**) and is implemented by `sfbench.phoneme.folding`. It is applied unchanged to both WikiPron/CMUdict reference IPA and the wav2vec2 phoneme recognizer's IPA output. This table is fixed before calibration scoring; do not alter it after choosing the threshold.

The following characters are deleted wherever they occur:

| Character | Name | Reason |
| --- | --- | --- |
| `ˈ` | primary stress | Stress is not scored |
| `ˌ` | secondary stress | Stress is not scored |
| `ː` | long mark | Vowel/consonant length is not scored |
| `ˑ` | half-long mark | Vowel/consonant length is not scored |
| `͡` | top tie bar | Tie-bar typography is not scored |
| `͜` | bottom tie bar | Tie-bar typography is not scored |

These aliases are replaced before phone segmentation:

| Input | Canonical output | Reason |
| --- | --- | --- |
| `ɹ` | `r` | Alveolar approximant and rhotic `r` notation are unified |
| `ɡ` | `g` | Script `g` and ordinary `g` are unified |
| `ɫ` | `l` | Dark and plain lateral notation are unified |
| `ɚ` | `ər` | Rhotic schwa is written as schwa plus rhotic `r` |
| `ɝ` | `ɜr` | Rhotic open-mid central vowel is written as vowel plus rhotic `r` |

After folding, the following compound phones are greedily recognized as one phone, longest match first:

| Kind | Canonical phones |
| --- | --- |
| Affricates | `tʃ`, `dʒ`, `ts`, `dz` |
| Diphthongs | `aɪ`, `aʊ`, `eɪ`, `oʊ`, `ɔɪ`, `ɪə`, `eə`, `ʊə` |
| Rhotic vowels | `ər`, `ɜr`, `ɑr`, `ɔr`, `ɛr`, `ɪr`, `ʊr` |

All other IPA symbols are identity-mapped, one Unicode symbol per phone. Whitespace, `|`, and `·` are ignored as decoder/word separators. Other combining marks are retained with their base symbol. No other vowel or consonant contrasts are collapsed. In particular, `ə` and `ɐ`, `ɪ` and `i`, and `ɾ` and `r` remain distinct.

## PER

The scorer normalizes reference and hypothesis with the same table, then computes Levenshtein edit distance at the phone-token level divided by the number of reference phones. An item with multiple accepted IPA variants receives the minimum PER across variants. Items whose merged labels contain a token with `source: none` are uncovered and are excluded from phoneme scoring.

PER is reported separately for items whose tokens are labeled `wikipron` only, `cmudict` only, or `both`, so source-dependent differences remain visible. Threshold `tau` is selected on the calibration half only by maximizing balanced accuracy. The held-out half is evaluated only after the chosen value is frozen in `configs/phoneme.yaml`.
