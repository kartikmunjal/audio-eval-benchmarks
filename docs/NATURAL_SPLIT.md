# Wikipedia natural split

`scripts/build_natural.py` samples row groups uniformly from all 41 parquet
shards in the pinned `wikimedia/wikipedia` `20231101.en` snapshot. Set the
sample with `--groups` and `--seed`; the task defaults are 100 row groups and
seed `20261209`. The optional `wikipedia-data` extra supplies PyArrow for
reading byte ranges directly from the pinned shards.

The builder uses `src/sfbench/items/natural_labels.py` to parse the literal
written target. It excludes years, date/time fragments, product digits,
pre-decimal currency, Roman numerals, and acronym fragments. Currency targets
include scale words and their canonical value reflects the scale. Names are
full person names only, supported by a person-description cue, and are
deduplicated by person. Domain terms must pass the fixed wordfreq threshold,
occur in a matching technical context (or be intrinsically technical), and
have WikiPron coverage for every token. Domain terms and acronyms/IDs are
deduplicated across the split. The exact source and threshold are recorded in
[`SOURCES.md`](SOURCES.md).

Each output row uses `split="natural"`, `source="wikipedia"`, and
`reviewed=false`, with the article title and a MediaWiki revision ID from the
dump cutoff. The derived sentence data is subject to Wikipedia's CC BY-SA 3.0
and GFDL terms. The dataset snapshot and attribution instructions are in
[`SOURCES.md`](SOURCES.md).

`sfbench items check-natural-overlap` compares natural rows with controlled
dev/test items. `sfbench items check-overlap TRAIN.jsonl` includes natural rows
in the frozen benchmark set checked by the training guard.

## Amendment 6 blind packet and Qwen rerun

The original Qwen request did not include `item_id`, a category field, or
separate metadata. Its exact per-item JSON fields were:

```json
{
  "model": "/home/kartik/code/spoken-form-bench/models/qwen/qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf",
  "messages": [{"role": "user", "content": "the exact contents of data/handchecks/natural_qwen_rater_prompt.txt, with {sentence} and {span} replaced by the current row values"}],
  "temperature": 0.0,
  "seed": 20261209,
  "max_tokens": 64
}
```

The prompt text contains only the sentence and span placeholders; output IDs
were added locally after each response. The previous packet and request order
were grouped by category, so category/order was exposed by the sequence of
requests. The Qwen output committed in `d35f0b7` is therefore **contaminated**
and retained only as historical output; it is not used as the Amendment 6
rerating. The replacement packet contains only `id`, `sentence`, and `span`,
uses deterministic opaque 8-hex IDs and a fixed shuffle seed, and keeps its
separate ID map out of the rater input. The replacement output is
`data/handchecks/natural_rater_qwen_rebuild.jsonl`.

## Three-rater label agreement

The blind rater packet is `data/handchecks/natural_rater_packet.jsonl`; it
contains only opaque id, sentence, and span. The separate
`data/handchecks/natural_rater_id_map.jsonl` is never read by either model
rater. Rater 1's parser baseline is in
`data/handchecks/natural_rater_parser.jsonl`. Qwen's prompt is committed at
`data/handchecks/natural_qwen_rater_prompt.txt`. Rater 3's placeholder is
`data/handchecks/natural_rater_claude.jsonl`. The local final-evaluation and
scoring command is `scripts/natural_rater_agreement.py`; run `prepare`, then
`run-qwen`, then `score` after Claude ratings are supplied. The score command
validates opaque ids, preserves invalid rater values, and does not write to any
rater input file.

### Prior Amendment 2 selection funnel (superseded)

The following counts describe the earlier 360-item draft only. That set and
its grouped-order Qwen rating are superseded by the Amendment 6 rebuild below.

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

### Amendment 6 selection funnel

The builder printed this ordered funnel over the 100 seeded row groups from
the pinned dump (2,242,545 sentences). Revision lookup stops once 60 valid
items are available for a category; `not checked after quota` is shown so the
revision stage does not imply a full-pool revision scan.

| Category | Raw | Rule excluded | Rule eligible | Parser unlabelable | Parser labelable | Duplicate entities/terms/acronyms | Unique pool | Revision checked | No pre-cutoff revision | Revision valid in checked pool | Not checked after quota | Sampled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| numbers | 1,486,033 | 1,056,873 | 429,160 | 0 | 429,160 | 0 | 429,160 | 70 | 0 | 70 | 413,559 | 60 |
| dates_times | 131,024 | 20 | 131,004 | 104 | 130,900 | 0 | 130,900 | 70 | 1 | 69 | 130,562 | 60 |
| currency | 17,290 | 123 | 17,167 | 0 | 17,167 | 0 | 17,167 | 70 | 2 | 68 | 17,005 | 60 |
| phone_id_acronym | 359,419 | 63,639 | 295,780 | 0 | 295,780 | 241,812 | 53,968 | 70 | 3 | 67 | 33,226 | 60 |
| names | 222,917 | 211,030 | 11,887 | 9,347 | 2,540 | 1,069 | 1,471 | 70 | 2 | 68 | 1,401 | 60 |
| domain_terms | 57,405 | 55,973 | 1,432 | 232 | 1,200 | 1,098 | 102 | 35 | 0 | 35 | 0 | 35 |

The final set contains 335 items. The domain-term shortfall is 25: only 35
unique eligible items in the sampled pool had a pre-cutoff Wikipedia revision.
No Amendment 6 filter was relaxed. The initial overlap check found the written
target/value `2100` in a controlled item; the builder was rerun with
`--exclude-target 2100` and the overlap check then passed with no overlaps.
`data/heldout/natural.jsonl` was rebuilt from the pinned dump with seed
`20261209`.

### Raters and scoring

The model prompt requires one of the six categories or `not_a_target`, a
normalized value, and a usable flag. Qwen generation uses temperature 0 and a
fixed seed. The scoring script reports pairwise Cohen kappa and Fleiss kappa
for category labels, plus pairwise and three-way exact value agreement after
normalization, pooled and per category. It uses 10,000 item bootstrap
resamples with seed `20261209` for 95% intervals. An item is accepted only
when all three raters agree on category and value and all mark it usable, and
all values pass the category format check. Remaining items are written side by
side to `data/handchecks/natural_adjudication.jsonl`.

#### Invalid-value scoring rule (set before agreement scoring)

After the Claude-format validator flagged four values, and before any
agreement was computed, we fixed this rule for all three raters: a value that
does not match its category's prompt format is retained unchanged in its rater
file, counted as a value disagreement, and disqualifies the item from automatic
acceptance. Its category still contributes to category agreement. Qwen parse
errors likewise count as disagreements and remain category labels. The four
Claude values flagged by the validator were `2015` (`3b5e672e`), `1996`
(`6ef54fac`), `0684` (`075b1da7`), and `-0245` (`10ee7cdc`); they are year-like
strings where the prompt requires a full date or time. The Claude file was not
edited.

The contaminated historical Qwen run completed on CPU using llama.cpp `b12939`, 8 threads, a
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
verbatim on its `parse_error` row. These are contaminated historical rater
outputs only; agreement and kappa have not been computed. The counts above
describe the contaminated historical output only.

### Amendment 6 Qwen rerating

The replacement Qwen run used the same local Q4_K_M model, llama.cpp `b12939`,
CPU backend, 8 threads, 2048-token context, seed `20261209`, temperature `0`,
and 64-token output limit. It completed all 335 opaque-ID packet rows. The
metadata records the item-set fingerprint, source commit `a7404c7`, system
version, seed, timestamps, and a resumable elapsed wall time of 2,569.262
seconds (including pauses between resumes). Output is
`data/handchecks/natural_rater_qwen_rebuild.jsonl`.

| Qwen output category | Rows |
|---|---:|
| numbers | 43 |
| dates_times | 67 |
| currency | 60 |
| phone_id_acronym | 6 |
| names | 101 |
| domain_terms | 38 |
| not_a_target | 16 |
| parse_error | 4 |
| **Total** | **335** |

Qwen marked 315 rows usable and 20 unusable. Four malformed replies were
preserved verbatim in their `parse_error` rows.

### Agreement and adjudication

The pooled Cohen/Fleiss kappa and exact-value agreement estimates, pairwise
category confusion matrices, and parser-category agreement shares with
10,000-resample 95% bootstrap intervals are recorded in
`results/validation/natural_agreement.txt`. Per-category kappa is undefined
when one rater's labels are constant. The run found 7 invalid Qwen values
and 4 Qwen parse errors; the parser had 0 invalid values and 0 parse errors;
Claude had the 4 invalid date/time values listed above and 0 parse errors.
Using the unanimous category/value/usable rule, 184 items were accepted and
151 were queued for author adjudication. The queue in
`data/handchecks/natural_adjudication.jsonl` contains each item's sentence,
span, mapped item id, and all three rater answers side by side. Counts by
natural category are in the result report.

The pre-adjudication `data/heldout/natural.jsonl` remains unchanged. The final
reviewed split is `data/heldout/natural_final.jsonl`: it contains 184
`label_source=unanimous` items and 125 `label_source=adjudicated` items. The
final category counts are:

| Category | Items |
|---|---:|
| numbers | 50 |
| dates_times | 58 |
| currency | 56 |
| phone_id_acronym | 50 |
| names | 60 |
| domain_terms | 35 |
| **Total** | **309** |

Claude served as the adjudicator. Claude saw the rater outputs, so adjudication
was not blind, and it was not performed by a human. The Claude rater
instructions used the same category definitions as the parser.

There were 26 exclusions, grouped by the reason that made each item unsuitable:

| Reason group | Count | Items and reasons |
|---|---:|---|
| Numeric, calendar, or temporal fragments | 7 | `natural-numbers-0024`, `0029`, `0035`, and `0057` are years; `natural-dates_times-0023` is a Bikram date; `natural-dates_times-0052` is a duration/table entry rather than a clock time; `natural-phone_id_acronym-0005` is the date AD 684, not an ID. |
| Currency unresolved or unsupported | 5 | `natural-currency-0006` omits the crore scale; `0008` omits the million scale in a range; `0026` has an ambiguous elided million scale; `0027` uses pre-decimal £5/3/-; `0056` is cut off at `$31.` |
| Invalid, non-acronym, or ambiguous IDs | 9 | `natural-phone_id_acronym-0002` is emphasis; `0007` a coin-legend fragment; `0017` a designation fragment; `0034` “PART”; `0035` a designation fragment; `0042` “WRECK”; `0044` a surname; `0054` “MSS” meaning manuscripts; `0059` “BYU31” joins a team name and score. |
| Non-standalone number notation or markup | 5 | `natural-numbers-0018` is a table decimal fragment; `0033` a 5-0 score; `0038` a 14:1 ratio; `0039` a citation; `0052` the digit in `1,3-dioxane`. |

Eleven adjudicated items violated the Amendment 6 builder rules and were caught
by review: the year/date exclusions `natural-numbers-0024`, `0029`, `0035`,
`0057`; the chemical-name digit `natural-numbers-0052`; omitted or unsupported
currency scales/pre-decimal currency `natural-currency-0006`, `0008`, `0027`;
the date misclassified as an ID `natural-phone_id_acronym-0005`; and designation
fragments `natural-phone_id_acronym-0017` and `0035`. A bare `$` is interpreted
as USD by the natural-label parser.
