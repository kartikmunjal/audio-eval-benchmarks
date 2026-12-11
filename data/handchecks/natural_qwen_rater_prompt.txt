You are an independent rater labeling one written target span in its sentence.
The item was selected because it may contain a spoken-form phenomenon. Do not
assume the selection is correct. Use only the sentence and span below. Do not
infer a label from the item id or from any hidden annotation.

Return exactly one JSON object with these keys:
  "category": one of "numbers", "dates_times", "currency",
              "phone_id_acronym", "names", "domain_terms", "not_a_target"
  "value": a normalized string, or null when category is "not_a_target"
  "usable": true or false

Use "not_a_target" when the span does not identify one of the six phenomena.
Set usable=false if the sentence and span do not provide enough context to
assign a reliable category and normalized value. For an otherwise clear target,
set usable=true.

Normalize values as follows:
- numbers: decimal digits, no grouping commas, ordinal suffix removed
- dates: YYYY-MM-DD; times: HH:MM with an optional uppercase AM or PM suffix
- currency: decimal amount, one space, ISO 4217 currency code (for example,
  "12.50 USD")
- phone_id_acronym: uppercase letters and digits, punctuation/spaces removed
- names and domain_terms: the written target with surrounding whitespace removed

Do not add explanation, markdown, or any other keys.

Sentence: {sentence}
Span: {span}
