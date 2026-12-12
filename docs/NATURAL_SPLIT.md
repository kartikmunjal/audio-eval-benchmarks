# Wikipedia natural split

`scripts/build_natural.py` samples row groups uniformly from all 41 parquet
shards in the pinned `wikimedia/wikipedia` `20231101.en` snapshot. Set the
sample with `--groups` and `--seed`; the task defaults are 100 row groups and
seed `20261209`. The optional `wikipedia-data` extra supplies PyArrow for
reading byte ranges directly from the pinned shards.

The builder uses `src/sfbench/items/natural_labels.py` to parse the literal
written target. That module does not import the transcript normalizer. It
accepts dates and times, numeric values, a defined set of currency formats,
phone numbers, alphanumeric IDs, and acronyms. A target the written-form
parser cannot label is dropped and printed by the builder. For names, the
builder requires the article title to lead a sentence with a person or company
cue and requires WikiPron
coverage for every token in the article title. Domain terms come from a
curated medical, legal, and finance vocabulary and are also retained only
when every token has WikiPron coverage.

Each output row uses `split="natural"`, `source="wikipedia"`, and
`reviewed=false`, with the article title and a MediaWiki revision ID from the
dump cutoff. The derived sentence data is subject to Wikipedia's CC BY-SA 3.0
and GFDL terms. The dataset snapshot and attribution instructions are in
[`SOURCES.md`](SOURCES.md).

`sfbench items check-natural-overlap` compares natural rows with controlled
dev/test items. `sfbench items check-overlap TRAIN.jsonl` includes natural rows
in the frozen benchmark set checked by the training guard.

## Amendment 2 three-rater label agreement

The blind rater packet is `data/handchecks/natural_rater_packet.jsonl`; it
contains only item id, sentence, and span. Rater 1's parser baseline is in
`data/handchecks/natural_rater_parser.jsonl`. Qwen's prompt is committed at
`data/handchecks/natural_qwen_rater_prompt.txt`. Rater 3's placeholder is
`data/handchecks/natural_rater_claude.jsonl`. The local final-evaluation and
scoring command is `scripts/natural_rater_agreement.py`; run `prepare`, then
`run-qwen`, and run `score` only after all 360 Claude answers have been supplied.
It refuses to compute agreement while the Claude file is empty or absent.

### Part A selection funnel

The following counts were printed by `uv run python
scripts/natural_rater_agreement.py prepare`, using the frozen candidate cache
and natural split:

| Category | Candidate spans found | Parser-labelable | Parser-unlabelable | Sampled into final 360 |
|---|---:|---:|---:|---:|
| numbers | 13,021 | 13,021 | 0 | 60 |
| dates_times | 2,972 | 2,972 | 0 | 60 |
| currency | 345 | 345 | 0 | 60 |
| phone_id_acronym | 6,102 | 6,102 | 0 | 60 |
| names | 120 | 120 | 0 | 60 |
| domain_terms | 1,445 | 1,445 | 0 | 60 |
| **Total** | **24,005** | **24,005** | **0** | **360** |

The exact count of sentences scanned was not persisted in the frozen builder
cache and cannot be recovered from the selected 360 rows. It is therefore
reported as unavailable rather than estimated. Parser success **was a filter
for inclusion** for numeric, date/time, currency, and phone/ID/acronym
candidates: the builder only admitted successfully parsed spans. Names and
domain terms used separate article-cue/title and WikiPron eligibility rules;
written-form parser success was not their inclusion filter. No items were
refilled or changed for this audit. The cache's parser-unlabelable values are
unique span strings (not occurrence counts).

### Raters and scoring

The model prompt requires one of the six categories or `not_a_target`, a
normalized value, and a usable flag. Qwen generation uses temperature 0 and a
fixed seed. The scoring script reports pairwise Cohen kappa and Fleiss kappa
for category labels, plus pairwise and three-way exact value agreement after
normalization, pooled and per category. It uses 10,000 item bootstrap
resamples with seed `20261209` for 95% intervals. An item is accepted only
when all three raters agree on category and value and all mark it usable;
remaining items are written side by side to
`data/handchecks/natural_adjudication.jsonl`. Kappa is not computed until the
Claude ratings file is supplied.

The local Qwen run completed on CPU using llama.cpp `b12939`, 8 threads, a
2048-token context, seed `20261209`, temperature `0`, and a 64-token output
limit. It wrote all 360 rows in 2,376.234 seconds. Its output is
`data/handchecks/natural_rater_qwen.jsonl`; the metadata header records the
model and executable hashes, prompt hash, runtime configuration, and start/end
timestamps.

| Qwen output category | Rows |
|---|---:|
| numbers | 16 |
| dates_times | 101 |
| currency | 60 |
| phone_id_acronym | 5 |
| names | 101 |
| domain_terms | 33 |
| not_a_target | 43 |
| parse_error | 1 |
| **Total** | **360** |

Qwen marked 318 rows usable and 42 unusable. The malformed reply was preserved
verbatim on its `parse_error` row. These are rater outputs only; agreement and
kappa have not been computed because the Claude ratings file is still empty.
