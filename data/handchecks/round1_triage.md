# Round 1 disagreement triage

The recorded `results/validation/round1.txt` contains only `sfbench: command not found`; the disagreement rows below are reconstructed from the round 1 validation output captured before the fixes. Expected outcomes are checked against the PREREG scoring rules. No case is classified LABEL? because each expected pass and value is consistent with those rules.

## Currency spoken amounts and digit-word hybrids

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| currency-hc-003 | seven hundred forty-four thousand three hundred twenty-1 Swiss francs  five rappen | pass; 744321.05 CHF | FAIL; parsed=1.00 CHF | SCORER | Currency spoken-form parser chose an isolated digit instead of combining digit-word hybrids, the major-unit phrase, and minor units. |
| currency-hc-004 | 6 hundred  fifty-nine thousand six hundred  sixty-eight yen | pass; 659668 JPY | FAIL; parsed=6 JPY | SCORER | Currency spoken-form parser chose the leading digit instead of combining a digit with hundred/thousand scales. |
| currency-hc-005 | nine hundred fifty-five thousand five hundred fifty euros  1 cent | pass; 955550.01 EUR | FAIL; parsed=1.00 EUR | SCORER | Currency spoken-form parser chose the minor-unit digit instead of combining the full major and minor amount. |
| currency-hc-008 | 5 thousand six hundred fifty-eight euros | pass; 5658.00 EUR | FAIL; parsed=5.00 EUR | SCORER | Currency spoken-form parser chose the leading digit instead of combining the full spoken major amount. |
| currency-hc-009 | 1 hundred  forty-five thousand seven hundred  ninety-seven dollars  one cent | pass; 145797.01 USD | FAIL; parsed=1.00 USD | SCORER | Currency spoken-form parser chose the leading digit instead of combining a digit-word hybrid with the full amount. |
| currency-hc-010 | 1 hundred forty thousand three hundred three Swiss francs  seventy-five rappen | pass; 140303.75 CHF | FAIL; parsed=1.00 CHF | SCORER | Currency spoken-form parser chose the leading digit instead of combining a digit-word hybrid with the full amount. |
| currency-hc-013 | six hundred fifty-six thousand 2 hundred eighty-two Canadian dollars  seventy-five cents | pass; 656282.75 CAD | FAIL; parsed=2.00 CAD | SCORER | Currency spoken-form parser chose the isolated hundreds digit instead of combining the full amount. |
| currency-hc-014 | six hundred  five thousand seven hundred  ninety-1 Swiss francs  ninety-nine rappen | pass; 605791.99 CHF | FAIL; parsed=1.00 CHF | SCORER | Currency spoken-form parser chose a trailing digit instead of combining the full amount. |
| currency-hc-015 | seven hundred forty-3 thousand eight hundred eighty-nine dollars  ten cents | pass; 743889.10 USD | FAIL; parsed=3.00 USD | SCORER | Currency spoken-form parser chose a trailing digit instead of combining the full amount. |
| currency-hc-018 | eight hundred thirty thousand 1 hundred fifty-one yen | pass; 830151 JPY | FAIL; parsed=1 JPY | SCORER | Currency spoken-form parser chose the hundreds digit instead of applying the surrounding scale words. |
| currency-hc-019 | three hundred  forty-eight thousand two hundred  sixty-eight Australian dollars  1 cent | pass; 348268.01 AUD | FAIL; parsed=1.00 AUD | SCORER | Currency spoken-form parser chose the minor-unit digit instead of combining the full amount. |
| currency-hc-020 | seven hundred sixty-six thousand fifty-1 euros  fifty cents | pass; 766051.50 EUR | FAIL; parsed=1.00 EUR | SCORER | Currency spoken-form parser chose a trailing digit instead of combining the full amount. |
| currency-hc-024 | six hundred  fifty-seven thousand seven hundred  fifty-seven euros  twenty-5 cents | pass; 657757.25 EUR | FAIL; parsed=5.00 EUR | SCORER | Currency spoken-form parser chose a trailing digit instead of combining the full major and minor amount. |
| currency-hc-025 | 2 hundred seventy-seven thousand four hundred eighteen Australian dollars | pass; 277418.00 AUD | FAIL; parsed=2.00 AUD | SCORER | Currency spoken-form parser chose the leading digit instead of applying hundred/thousand scales. |

## Indian lakh and thousand grouping

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| currency-hc-023 | four lakh fifty-2 thousand five hundred eighteen rupees  ten paise | pass; 452518.10 INR | FAIL; parsed=2.00 INR | SCORER | Currency spoken-form parser chose an isolated digit instead of applying Indian lakh/thousand scales. |

## Numeric major and minor currency amounts with grouped non-USD values

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| currency-cl-003 | 108,662 euros and 25 cents | pass; 108662.25 EUR | FAIL; parsed=108662.00 EUR | SCORER | Currency parser ignored numeric minor units after the major-unit marker. |

## Date ordinal day and year selection

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| dates_times-hc-018 | the sixth of December, 2 thousand  twenty-four | pass; 2024-12-06 | FAIL; parsed=1024-12-02 | SCORER | Date parser selected the first digit of the year as the day and then misparsed the remaining year. |
| dates_times-cl-003 | 1st of October 2029 | pass; 2029-10-01 | FAIL; parsed=unparseable | SCORER | Date parser did not recognize a numeric ordinal day before the month name. |
| dates_times-cl-004 | 11th June 2027 | pass; 2027-06-11 | FAIL; parsed=unparseable | SCORER | Date parser did not recognize a numeric ordinal day before the month name. |

## Clock meridiem and compact 24-hour form

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| dates_times-cl-005 | 9:15 p.m. | pass; 21:15 | FAIL; parsed=09:15 | SCORER | Clock parser did not normalize a dotted p.m. suffix to PM. |
| dates_times-cl-008 | 0600 | pass; 06:00 | FAIL; parsed=unparseable | SCORER | Clock parser did not recognize compact four-digit 24-hour time. |

## Decimal number with a scale word

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| numbers-cl-005 | 83.809 billion | pass; 83809000000 | FAIL; parsed=83.809 | SCORER | Number parser returned the decimal mantissa instead of multiplying by the spoken billion scale. |

## Spoken ID letter and number segments

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| phone_id_acronym-hc-002 | t r one thousand four hundred thirty-eight m three | pass; TR1438M3 | FAIL; parsed=unparseable | SCORER | Identifier parser could not segment spoken letter groups and a multiword number into target ID parts. |
| phone_id_acronym-hc-017 | p x one thousand four hundred thirty-six k one | pass; PX1436K1 | FAIL; parsed=unparseable | SCORER | Identifier parser could not segment spoken letter groups and a multiword number into target ID parts. |
| phone_id_acronym-hc-022 | t r one thousand four hundred twenty-eight c two | pass; TR1428C2 | FAIL; parsed=unparseable | SCORER | Identifier parser could not segment spoken letter groups and a multiword number into target ID parts. |

## Phone +1 equivalence and exact extension comparison

| case_id | transcript | expected (outcome; value) | scorer output | verdict | reasoning |
|---|---|---|---|---|---|
| phone_id_acronym-cl-002 | 503-555-1001 | pass; +15035551001 | PASS; parsed=5035551001 | SCORER | Validator compared the parsed ten-digit US number literally to +1-prefixed proposed_value, even though omission of +1 is allowed. |
| phone_id_acronym-cl-003 | 1-212-555-1004, extension 204 | pass; +12125551004 ext 204 | FAIL; parsed=12125551004 ext 204 | SCORER | Phone scorer did not apply the allowed omitted +1 equivalence while still comparing the extension exactly. |

## LABEL? cases

None. All 27 expected-pass labels and proposed values in the disagreement list are consistent with the preregistered scoring rules.
