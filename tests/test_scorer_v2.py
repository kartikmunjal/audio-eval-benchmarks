"""Scorer v2 (Amendment 12.3): token normalization, window selection and the 12.3(d) corrections."""

import pytest

from sfbench.items.schema import Item
from sfbench.normalize import scorer_v2 as v2
from sfbench.normalize.parser import score_transcript


def item(category, written, span, value):
    return Item(id="t", category=category, written=written, target_span=span, value=value, accepted_spoken=["x"])


def test_version_is_2_0_0():
    assert v2.SCORER_VERSION == "2.0.0"


@pytest.mark.parametrize("text,tokens", [
    ("eighteen forty four", ["1844"]),
    ("nineteen oh five", ["1905"]),
    ("two thousand six", ["2006"]),
    ("twenty twenty four", ["2024"]),
    ("one hundred and twenty three", ["123"]),
    ("thirty five", ["35"]),
    ("sixty-six", ["66"]),
    ("eight-five", ["8", "5"]),
    ("three point one four", ["3.14"]),
    ("twenty seventh of November", ["27th", "of", "november"]),
    ("nine thirty p.m.", ["9", "30", "pm"]),
    ("five million dollars", ["5", "million", "dollars"]),
    ("fifteen percent", ["15", "percent"]),
    ("one four zero one", ["1", "4", "0", "1"]),
    ("Rs. 5,000", ["rs", "5000"]),
    ("The 20 million", ["the", "20", "million"]),
])
def test_tokenize(text, tokens):
    assert v2.tokenize(text) == tokens


def test_alignment_is_minimum_edit_distance_with_diagonal_preference():
    pairs = v2.align(["a", "b", "c"], ["a", "x", "c"])
    assert pairs == [(0, 0), (1, 1), (2, 2)]
    assert v2.align(["a", "b"], ["a"]) == [(0, 0), (1, None)]


CASES = [
    (item("numbers", "He scored an 8-5 record in 2007.", "5", "5"), "he scored an eight-five record in 2007", True),
    (item("numbers", "He scored an 8-5 record.", "5", "5"), "he scored an eight record", False),
    (item("numbers", "The 20 million passengers came.", "20", "20"), "the twenty million passengers came", True),
    (item("numbers", "They paid 5,000,000 in tax.", "5,000,000", "5000000"), "they paid five million in tax", True),
    (item("numbers", "He came 5th overall.", "5th", "5"), "he came five overall", False),
    (item("numbers", "He came 5th overall.", "5th", "5"), "he came fifth overall", True),
    (item("dates_times", "It ended on 27th of November 2012 there.", "27th of November 2012", "2012-11-27"),
     "it ended on twenty seventh of november two thousand twelve there", True),
    (item("dates_times", "He died on October 7, 1844 in town.", "October 7, 1844", "1844-10-07"),
     "he died on october seventh, eighteen, forty four in town", True),
    (item("dates_times", "He died on October 7, 1844 in town.", "October 7, 1844", "1844-10-07"),
     "he died on october eighth eighteen forty four in town", False),
    (item("dates_times", "At 1.30 pm the bell rang.", "1.30 pm", "01:30 PM"), "at 1.30 pm the bell rang", True),
    (item("dates_times", "At 1:30 pm the bell rang.", "1:30 pm", "01:30 PM"), "at one thirty p.m. the bell rang", True),
    (item("dates_times", "At 9 pm the bell rang.", "9 pm", "21:00"), "at 9 p.m. the bell rang", True),
    (item("dates_times", "At 1:30 pm the bell rang.", "1:30 pm", "01:30 PM"), "at one thirty the bell rang", False),
    (item("dates_times", "On 01/07/2025 we met.", "01/07/2025", "2025-01-07"), "on 01/07/2025 we met", True),
    (item("dates_times", "On 01/07/2025 we met.", "01/07/2025", "2025-01-07"), "on 07/01/2025 we met", False),
    (item("currency", "The fee was $5 million last year.", "$5 million", "5000000 USD"),
     "the fee was five million dollars last year", True),
    (item("currency", "The fee was ₹5,000 last year.", "₹5,000", "5000.00 INR"),
     "the fee was Rs. 5,000 last year", True),
    (item("currency", "The fee was ₹5,000 last year.", "₹5,000", "5000.00 INR"),
     "the fee was five thousand rupees last year", True),
    (item("currency", "The fee was ₹5,000 last year.", "₹5,000", "5000.00 INR"),
     "the fee was Rs. 6,000 last year", False),
    (item("phone_id_acronym", "The NATO treaty held.", "NATO", "NATO"), "the n a t o treaty held", True),
    (item("phone_id_acronym", "The NATO treaty held.", "NATO", "NATO"), "the nato treaty held", True),
    (item("phone_id_acronym", "The NATO treaty held.", "NATO", "NATO"), "the n a t treaty held", False),
    (item("phone_id_acronym", "Read QX-1401-B2 now.", "QX-1401-B2", "QX1401B2"), "read q x fourteen oh one b two now", True),
]


@pytest.mark.parametrize("it,transcript,expected", CASES)
def test_verdicts(it, transcript, expected):
    assert v2.score_v2(transcript, it) is expected


def test_an_empty_window_fails_and_a_deleted_target_leaves_one():
    detail = v2.score_v2_detail("he scored an record", item("numbers", "He scored an 8-5 record.", "5", "5"))
    assert not detail.verdict


def test_names_and_domain_terms_keep_the_amendment_9_rule():
    it = item("names", "The glossary entry is Quetiapine.", "Quetiapine", "quetiapine")
    for transcript in ("The glossary entry is Quetiapine.", "something else entirely"):
        assert v2.score_v2(transcript, it) == bool(score_transcript(transcript, it))


def test_window_is_only_the_aligned_span_so_other_values_do_not_count():
    it = item("numbers", "In 1990 he had 5 sons and 7 daughters.", "5", "5")
    assert v2.score_v2("in 1990 he had five sons and seven daughters", it)
    assert not v2.score_v2("in 1990 he had seven sons and five daughters", it)
