# External pronunciation sources

## Natural-split Wikipedia source

Natural examples are sampled from the English Wikipedia dump in the Hugging Face
dataset [`wikimedia/wikipedia`](https://huggingface.co/datasets/wikimedia/wikipedia),
config `20231101.en`, pinned to revision
[`b04c8d1ceb2f5cd4588862100d08de323dccfbaa`](https://huggingface.co/datasets/wikimedia/wikipedia/tree/b04c8d1ceb2f5cd4588862100d08de323dccfbaa/20231101.en).
The pinned config contains 6,407,814 article rows in 41 parquet shards. The
builder samples parquet row groups with seed `20261209`, then samples 60 items
per category. Each item records its article title and the article revision
current at the dump cutoff (`2023-11-01T00:00:00Z`). These labels are derived
from Wikipedia text, not reviewed by a human. The dataset card lists CC
BY-SA 3.0 and GFDL terms; retain attribution to Wikipedia contributors and
comply with the applicable share-alike license when redistributing derived
sentences.

### Domain-term frequency screen (Amendment 6)

The builder uses `wordfreq==3.1.1`, English `large` wordlist, and
`zipf_frequency(term, "en", wordlist="large")`. The fixed eligibility limit is
Zipf frequency `<= 3.5`; terms with no frequency entry are excluded. The limit
is a source-code constant set before candidate sampling. The package is
available from [PyPI](https://pypi.org/project/wordfreq/), and its source and
data documentation are in the [wordfreq repository](https://github.com/rspeer/wordfreq).
The bundled `large_en.msgpack.gz` table SHA-256 is
`dffae8066b78dce0a6667cf5f58e567054f902674667090a7ac8a8a44628b05c`; the
downloaded 3.1.1 wheel SHA-256 was
`4b1c6ecffc6198be3396d5cf871c4423ca71c907c231348d352dd54d62b97473`.
The resource was downloaded successfully; no manual Windows download is
needed. `wordfreq` is distributed under Apache-2.0.

## WikiPron / Wiktionary

Pronunciation data were fetched from [CUNY-CL/WikiPron](https://github.com/CUNY-CL/wikipron), pinned to commit [`d282e848a211ea31cfd730f0ced8bc8cdab9e83d`](https://github.com/CUNY-CL/wikipron/tree/d282e848a211ea31cfd730f0ced8bc8cdab9e83d). Re-fetch the exact files with `python3 scripts/fetch_wikipron.py`; downloads are stored under the gitignored `data/external/wikipron/` directory.

The TSVs contain pronunciations mined from Wiktionary. Wiktionary text is available under the Creative Commons Attribution-ShareAlike license (CC BY-SA); attribute the source to Wiktionary contributors, accessed through WikiPron, and retain the applicable attribution and share-alike terms when redistributing derived data. The WikiPron software repository itself is Apache-2.0; that software license does not replace the Wiktionary data license.

Files fetched at the pinned revision:

| File | Section | Use |
| --- | --- | --- |
| `eng_latn_us_broad.tsv` | English | Preferred English IPA, US data |
| `eng_latn_uk_broad.tsv` | English | Preferred English IPA, UK data |
| `gle_latn_broad.tsv` | Irish (`gle`) | Source-language fallback |
| `pol_latn_broad.tsv` | Polish (`pol`) | Source-language fallback |
| `spa_latn_ca_broad.tsv` | Spanish (`spa`) | Source-language fallback |
| `spa_latn_la_broad.tsv` | Spanish (`spa`) | Source-language fallback |
| `eus_latn_broad.tsv` | Basque (`eus`) | Source-language fallback |
| `dan_latn_broad.tsv` | Danish (`dan`) | Source-language fallback |
| `swe_latn_broad.tsv` | Swedish (`swe`) | Source-language fallback |
| `deu_latn_broad.tsv` | German (`deu`) | Source-language fallback |
| `fra_latn_broad.tsv` | French (`fra`) | Source-language fallback |
| `cmn_hani_standard_broad.tsv` | Mandarin (`cmn`) | Source-language fallback |
| `ell_grek_broad.tsv` | Greek (`ell`) | Source-language fallback |
| `zul_latn_broad.tsv` | Zulu (`zul`) | Source-language fallback |
| `yor_latn_broad.tsv` | Yoruba (`yor`) | Source-language fallback |
| `hin_deva_broad.tsv` | Hindi (`hin`) | Source-language fallback |

No broad TSV for Czech, Vietnamese, Japanese, Russian, or Igbo was present in the pinned repository tree. Files and source commit are recorded here so the raw ignored downloads can be reproduced; raw TSVs are not committed.

## CMU Pronouncing Dictionary (CMUdict)

The secondary English pronunciation source is CMUdict from [cmusphinx/cmudict](https://github.com/cmusphinx/cmudict), pinned to commit [`74790861f652b15e4ac49015a90074ad62a27690`](https://github.com/cmusphinx/cmudict/tree/74790861f652b15e4ac49015a90074ad62a27690). Fetch and verify the files with `python3 scripts/fetch_cmudict.py`; raw files are stored in ignored `data/external/cmudict/`.

| File | Pinned URL | SHA-256 |
| --- | --- | --- |
| `cmudict.dict` | https://raw.githubusercontent.com/cmusphinx/cmudict/74790861f652b15e4ac49015a90074ad62a27690/cmudict.dict | `81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22` |
| `LICENSE` | https://raw.githubusercontent.com/cmusphinx/cmudict/74790861f652b15e4ac49015a90074ad62a27690/LICENSE | `bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a` |

CMUdict is distributed under the CMU license included with the dictionary (BSD-style redistribution terms). Attribute Carnegie Mellon University and the dictionary's volunteer contributors, retain the copyright, conditions, and disclaimer when redistributing the dictionary, and follow the complete text in the fetched `LICENSE` file. `scripts/fetch_cmudict.py` checks the recorded hashes before accepting the downloaded files.

### ARPABET conversion

CMUdict phones use this explicit mapping in `src/sfbench/items/pronunciations.py`:

| ARPABET | IPA | ARPABET | IPA | ARPABET | IPA |
| --- | --- | --- | --- | --- | --- |
| AA | ɑ | AE | æ | AH | ʌ |
| AO | ɔ | AW | aʊ | AY | aɪ |
| B | b | CH | tʃ | D | d |
| DH | ð | EH | ɛ | ER | ɝ |
| EY | eɪ | F | f | G | ɡ |
| HH | h | IH | ɪ | IY | i |
| JH | dʒ | K | k | L | l |
| M | m | N | n | NG | ŋ |
| OW | oʊ | OY | ɔɪ | P | p |
| R | ɹ | S | s | SH | ʃ |
| T | t | TH | θ | UH | ʊ |
| UW | u | V | v | W | w |
| Y | j | Z | z | ZH | ʒ |

The trailing ARPABET stress digit is handled separately: `0` is unstressed, `1` emits primary stress (`ˈ`), and `2` emits secondary stress (`ˌ`). Stress marks precede the syllable onset, using the longest suffix of the intervocalic consonants in the code's explicit English onset list; CMUdict does not provide syllable boundaries. `AH0` maps to schwa (`ə`) and `ER0` to (`ɚ`); stressed `AH` and `ER` map to (`ʌ`) and (`ɝ`). The conversion is a fixed phone mapping only and invokes no G2P system.
