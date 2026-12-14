import pytest

from sfbench.phase1 import (
    SAMPLE_SEEDS, attribution, babble_limit_seconds, decode_cap, family_fails, is_babble, tokens,
)


def test_seeds_follow_amendment_5():
    assert SAMPLE_SEEDS == (20261213, 20261214, 20261215)


def test_babble_limit_has_three_second_floor_and_scales_with_characters():
    assert babble_limit_seconds("Hi.") == 3.0
    assert babble_limit_seconds("x" * 150) == 30.0  # 3 * 150 / 15
    assert is_babble(30.01, "x" * 150)
    assert not is_babble(30.0, "x" * 150)


def test_decode_cap_is_three_times_tokens_plus_ten():
    assert tokens("For the quantity field, enter 301,813.") == ["for", "the", "quantity", "field", "enter", "301", "813"]
    assert decode_cap("For the quantity field, enter 301,813.") == 3 * 7 + 10


def test_family_majority_with_ties_failing():
    assert family_fails([True, True, True, False, False, False])  # 3 of 6 fail: tie fails
    assert not family_fails([True, True, True, True, False, False])
    assert family_fails([False])  # single-member family
    assert not family_fails([True])


def test_attribution_cases():
    assert attribution({"whisper": True, "moonshine": True}) == "tts"
    assert attribution({"whisper": False, "moonshine": False}) == "clean"
    assert attribution({"whisper": True, "moonshine": False}) == "recognizer"
    assert attribution({"whisper": False, "moonshine": True}) == "recognizer"
    with pytest.raises(ValueError):
        attribution({"whisper": True})
