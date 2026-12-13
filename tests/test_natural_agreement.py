import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.natural_rater_agreement import (
    _value_pair_agrees,
    _value_pair_included,
    _value_triple_agrees,
    _value_triple_included,
    value_is_valid,
)


def test_category_values_follow_prompt_formats():
    assert value_is_valid("numbers", "-24.5")
    assert not value_is_valid("numbers", "1,000")
    assert value_is_valid("dates_times", "2020-02-29")
    assert value_is_valid("dates_times", "09:30 PM")
    assert not value_is_valid("dates_times", "2015")
    assert not value_is_valid("dates_times", "-0245")
    assert not value_is_valid("dates_times", "9:30")
    assert value_is_valid("currency", "12.50 USD")
    assert not value_is_valid("currency", "12.50USD")
    assert value_is_valid("phone_id_acronym", "ABC123")
    assert not value_is_valid("phone_id_acronym", "ABC-123")
    assert value_is_valid("not_a_target", None)
    assert not value_is_valid("not_a_target", "")


def test_invalid_values_are_value_disagreements_and_block_acceptance():
    good = {"category": "dates_times", "value": "2020-01-01", "usable": True,
            "invalid_value": False, "parse_error": False}
    invalid = {"category": "dates_times", "value": "2015", "usable": False,
               "invalid_value": True, "parse_error": False}
    assert _value_pair_included(good, invalid)
    assert not _value_pair_agrees(good, invalid)
    assert _value_triple_included([good, good, invalid])
    assert not _value_triple_agrees([good, good, invalid])


def test_qwen_parse_errors_count_as_value_disagreements():
    parser = {"category": "numbers", "value": "42", "usable": True,
              "invalid_value": False, "parse_error": False}
    qwen_error = {"category": "parse_error", "value": None, "usable": False,
                  "invalid_value": False, "parse_error": True}
    assert _value_pair_included(parser, qwen_error)
    assert not _value_pair_agrees(parser, qwen_error)
    assert _value_triple_included([parser, qwen_error, parser])
    assert not _value_triple_agrees([parser, qwen_error, parser])
