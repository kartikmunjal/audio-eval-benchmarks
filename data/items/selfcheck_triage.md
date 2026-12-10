# Selfcheck failure triage

Counts below are failed accepted forms from the initial selfcheck, before parser fixes. Each row is one root cause. Counts sum to 260.

| Category | Pattern | Count | Example item IDs | Verdict | Fix |
| --- | --- | ---: | --- | --- | --- |
| dates_times | Compound ordinal days were split at the hyphen, and day tokens leaked into spoken-year parsing. | 55 | `dates_times-0004`, `dates_times-0006` | NORMALIZER | Tokenize hyphenated number words, combine tens plus ordinal units, and consume the complete day phrase before parsing the year. |
| dates_times | 12-hour clock phrases used separated `A M` or `P M` markers and spoken minute phrases. | 24 | `dates_times-0071`, `dates_times-0073` | NORMALIZER | Recognize split meridiem markers and parse hour/minute groups, including quarter and half phrases. |
| dates_times | 24-hour clocks were spoken as hour-minute groups, digit sequences, `oh`/zero prefixes, or “hundred” notation. | 38 | `dates_times-0096`, `dates_times-0097` | NORMALIZER | Parse spoken clock groups, digit-by-digit minutes, zero padding, midnight, and hour-hundred forms. |
| currency | Euro amounts with cents were classified as USD because the generic cents marker took precedence over the major unit. | 24 | `currency-0002`, `currency-0010` | NORMALIZER | Identify the major currency unit or explicit currency code before considering minor-unit words. |
| currency | Rupee amounts used the Indian `lakh` scale, which was missing from the number-word parser. | 11 | `currency-0006`, `currency-0014` | NORMALIZER | Add general lakh and crore scales to integer parsing. |
| phone_id_acronym | Phone extensions spoken digit by digit were parsed as ordinary number words. | 30 | `phone_id_acronym-0001`, `phone_id_acronym-0005` | NORMALIZER | Parse sequences of spoken digits as digit strings in extension fields. |
| phone_id_acronym | Alphanumeric ID number groups were spoken digit by digit or as mixed groups but parsed as summed cardinal values. | 69 | `phone_id_acronym-0041`, `phone_id_acronym-0042` | NORMALIZER | Parse digit sequences and grouped number words using the numeric field width from the ID format. |
| phone_id_acronym | Accepted acronym pronunciations were phonetic forms, not letter-name sequences, and had no generic alias handling. | 9 | `phone_id_acronym-0081`, `phone_id_acronym-0083` | NORMALIZER | Resolve spoken acronym aliases from the item's accepted forms at runtime, without hardcoded item IDs or phrase strings. |

## Label review

No failures were classified as LABEL. The failed date forms agree with their canonical values, including the spoken ordinal dates. The currency phrases express the stated currencies and amounts, the phone and ID forms express their digit sequences, and the acronym forms are pronunciations of their stated acronyms. No reviewed item lines were changed.
