# External pronunciation sources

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
