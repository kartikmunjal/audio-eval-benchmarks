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
