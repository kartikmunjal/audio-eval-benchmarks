import pytest

from sfbench.phase1 import (
    QWEN_SECONDS_PER_TOKEN, SAMPLE_SEEDS, attribution, babble_limit_seconds, decode_cap, family_fails, is_babble,
    qwen_max_new_tokens, synthesis_stop_seconds, tokens,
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


def test_stop_length_is_one_point_two_times_the_babble_limit():
    text = "x" * 150  # babble limit 30 s
    assert synthesis_stop_seconds(text) == pytest.approx(36.0)
    assert synthesis_stop_seconds("Hi.") == pytest.approx(3.6)
    for sample in ("Hi.", text, "The invoice amount is C$743,081.75."):
        tokens_cap = qwen_max_new_tokens(sample)
        assert tokens_cap * QWEN_SECONDS_PER_TOKEN >= synthesis_stop_seconds(sample)
        assert (tokens_cap - 1) * QWEN_SECONDS_PER_TOKEN < synthesis_stop_seconds(sample)
    assert QWEN_SECONDS_PER_TOKEN == pytest.approx(0.08)


def test_qwen_synthesis_stops_at_the_cap_and_leaves_short_clips_alone(monkeypatch):
    import numpy as np
    import soundfile as sf

    from sfbench.systems import phase1a

    class StubModel:
        def __init__(self, seconds):
            self.seconds, self.kwargs = seconds, None

        def generate_voice_clone(self, **kwargs):
            self.kwargs = kwargs
            return [np.ones(int(self.seconds * 24000), dtype=np.float32)], 24000

    monkeypatch.setattr(phase1a, "seed_everything", lambda seed: None)
    monkeypatch.setattr(phase1a, "_reference_text", lambda: "reference")
    text = "x" * 150  # babble limit 30 s, stop at 36 s
    for seconds, expect_samples, stopped in ((200.0, 36 * 24000, True), (10.0, 10 * 24000, False)):
        tts = phase1a.Qwen3TTSTTS.__new__(phase1a.Qwen3TTSTTS)
        tts._model, tts.last_synth = StubModel(seconds), {}
        path = tts.synthesize(text, "default", seed=1)
        try:
            data, rate = sf.read(path)
        finally:
            path.unlink(missing_ok=True)
        assert rate == 24000 and len(data) == expect_samples
        assert tts._model.kwargs["max_new_tokens"] == qwen_max_new_tokens(text)
        assert tts.last_synth["stopped"] is stopped
        assert (len(data) / rate > babble_limit_seconds(text)) is stopped  # a stopped clip is always babble
