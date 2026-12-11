import json
from pathlib import Path

import pytest

from sfbench.items import Item, read_jsonl
from sfbench.items import operations
from sfbench.items.overlap import find_training_overlaps
from sfbench.items.schema import write_jsonl
from sfbench.stats.tagged import tagged_item_summary
from sfbench.systems.cache import CachedRecognizer, CachedTextToSpeech
from sfbench.systems.manifest import verify_model_files
from sfbench.systems.smoke import run_smoke, smoke_items
from sfbench.systems.stubs import AdaptedWhisperRecognizer, DeepgramTTS, EdgeTTS, ElevenLabsSTT
from sfbench.training import run_with_overlap_check


def make_item(item_id: str, category: str, target: str, value: str) -> Item:
    return Item(item_id, category, target, target, value, [target], reviewed=True)


def make_freeze_items(count: int = 90) -> list[Item]:
    items = []
    for category in sorted(Item.CATEGORIES):
        for index in range(count):
            target = f"{category}-{index:03d}"
            items.append(make_item(f"{category}-{index:03d}", category, target, target))
    return items


def test_freeze_is_stratified_and_idempotent(tmp_path: Path, monkeypatch) -> None:
    items = make_freeze_items()
    monkeypatch.setattr(operations, "validate_reviewed_items", lambda _: items)
    monkeypatch.setattr(operations, "print_selfcheck", lambda _: 0)
    dev = tmp_path / "dev.jsonl"
    test = tmp_path / "test.jsonl"
    fingerprint = tmp_path / "FINGERPRINT"
    first = operations.freeze_reviewed_items("unused", dev, test, fingerprint)
    snapshot = (dev.read_bytes(), test.read_bytes(), fingerprint.read_bytes())
    second = operations.freeze_reviewed_items("unused", dev, test, fingerprint)
    assert first[0] == second[0]
    assert snapshot == (dev.read_bytes(), test.read_bytes(), fingerprint.read_bytes())
    assert len(read_jsonl(dev)) == 6 * 36
    assert len(read_jsonl(test)) == 6 * 54


def test_freeze_refuses_selfcheck_failure(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(operations, "validate_reviewed_items", lambda _: make_freeze_items())
    monkeypatch.setattr(operations, "print_selfcheck", lambda _: 1)
    with pytest.raises(ValueError, match="selfcheck failed"):
        operations.freeze_reviewed_items("unused", tmp_path / "dev", tmp_path / "test", tmp_path / "fingerprint")


def test_freeze_refuses_categories_below_ninety(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(operations, "validate_reviewed_items", lambda _: make_freeze_items(89))
    monkeypatch.setattr(operations, "print_selfcheck", lambda _: 0)
    with pytest.raises(ValueError, match="fewer than 90"):
        operations.freeze_reviewed_items("unused", tmp_path / "dev", tmp_path / "test", tmp_path / "fingerprint")


def test_overlap_check_finds_folded_names_in_both_splits(tmp_path: Path) -> None:
    dev_item = make_item("dev-name", "names", "Søren Müller", "Søren Müller")
    test_item = make_item("test-term", "domain_terms", "Ångström Method", "Ångström Method")
    dev, test = tmp_path / "dev.jsonl", tmp_path / "test.jsonl"
    write_jsonl([dev_item], dev)
    write_jsonl([test_item], test)
    training = tmp_path / "train.jsonl"
    training.write_text(json.dumps({"source": "SOREN-MULLER"}) + "\n" +
                        json.dumps({"target": ["angstrom-method"]}) + "\n", encoding="utf-8")
    overlaps = find_training_overlaps(training, dev, test, natural_file=None)
    assert [(overlap.item_id, overlap.line_number) for overlap in overlaps] == [
        ("dev-name", 1), ("test-term", 2),
    ]


def test_training_entrypoint_checks_overlap_before_calling_trainer(tmp_path: Path) -> None:
    item = make_item("dev-name", "names", "Søren Müller", "Søren Müller")
    dev, test, training = (tmp_path / name for name in ("dev.jsonl", "test.jsonl", "train.jsonl"))
    write_jsonl([item], dev)
    write_jsonl([], test)
    training.write_text(json.dumps({"written": "Soren Muller"}) + "\n", encoding="utf-8")
    called = False

    def trainer():
        nonlocal called
        called = True
        return "trained"

    with pytest.raises(ValueError, match="overlap was found"):
        run_with_overlap_check(training, trainer, dev_file=dev, test_file=test, natural_file=None)
    assert not called


def test_training_overlap_guard_includes_optional_natural_split(tmp_path: Path) -> None:
    natural = Item(
        id="natural-domain_terms-0001", category="domain_terms",
        written="The mortgage market changed after the policy announcement.", target_span="mortgage",
        value="mortgage", accepted_spoken=["mɔːɡɪdʒ"], split="natural", source="wikipedia",
        reviewed=False, article_title="Mortgage", revision_id="123456",
    )
    dev, test, natural_file, training = (tmp_path / name for name in
                                         ("dev.jsonl", "test.jsonl", "natural.jsonl", "train.jsonl"))
    write_jsonl([], dev)
    write_jsonl([], test)
    write_jsonl([natural], natural_file)
    training.write_text(json.dumps({"term": "mortgage"}) + "\n", encoding="utf-8")
    overlaps = find_training_overlaps(training, dev, test, natural_file)
    assert [(entry.item_id, entry.benchmark_field) for entry in overlaps] == [
        ("natural-domain_terms-0001", "value"),
    ]


def test_system_caches_process_each_input_once(tmp_path: Path) -> None:
    class TTS:
        name, version = "fake-tts", "1"
        calls = 0

        def synthesize(self, text: str, voice: str) -> Path:
            self.calls += 1
            result = tmp_path / "source.wav"
            result.write_text(text, encoding="utf-8")
            return result

    class ASR:
        name, version = "fake-asr", "1"
        calls = 0

        def transcribe(self, audio_path: str | Path) -> str:
            self.calls += 1
            return Path(audio_path).read_text(encoding="utf-8")

    tts, asr = TTS(), ASR()
    cached_tts = CachedTextToSpeech(tts, tmp_path / "cache")
    cached_asr = CachedRecognizer(asr, tmp_path / "cache")
    first = cached_tts.synthesize("same words", "voice-a")
    second = cached_tts.synthesize("same words", "voice-a")
    assert first == second
    assert cached_asr.transcribe(first) == "same words"
    assert cached_asr.transcribe(second) == "same words"
    assert tts.calls == 1
    assert asr.calls == 1


def test_model_loader_manifest_rejects_modified_assets(tmp_path: Path) -> None:
    asset = tmp_path / "model.bin"
    asset.write_bytes(b"verified model")
    import hashlib

    digest = hashlib.sha256(asset.read_bytes()).hexdigest()
    manifest = tmp_path / "MODELS.md"
    manifest.write_text(
        f"| File | Source URL | Revision | SHA256 |\n| --- | --- | --- | --- |\n"
        f"| `model.bin` | local | test | `{digest}` |\n",
        encoding="utf-8",
    )
    verify_model_files([asset], manifest_path=manifest, project_root=tmp_path)
    asset.write_bytes(b"changed model")
    with pytest.raises(ValueError, match="model SHA256 mismatch"):
        verify_model_files([asset], manifest_path=manifest, project_root=tmp_path)


def test_smoke_selects_only_dev_and_runs_ten_items(tmp_path: Path) -> None:
    categories = ("names", "domain_terms", "numbers", "dates_times", "currency")
    items = []
    for category in categories:
        for index in range(2):
            target = f"{category}-{index + 1}"
            value = {"dates_times": "2024-12-01", "currency": "1.00 USD"}.get(category, target)
            if category == "numbers":
                target = value = str(42 + index)
            if category == "currency":
                target = "$1.00"
            if category == "dates_times":
                target = value
            items.append(make_item(f"{category}-{index:03d}", category, target, value))
    dev = tmp_path / "dev.jsonl"
    write_jsonl(items, dev)
    assert len(smoke_items(dev)) == 10

    class TTS:
        name, version = "fake-tts", "1"

        def synthesize(self, text: str, voice: str) -> Path:
            audio = tmp_path / f"{text.replace('/', '_')}.wav"
            audio.write_text(text, encoding="utf-8")
            return audio

    class ASR:
        name, version = "fake-asr", "1"

        def transcribe(self, audio_path: str | Path) -> str:
            return Path(audio_path).read_text(encoding="utf-8")

    rows = run_smoke(dev, tts=TTS(), recognizer=ASR(), voice="test")
    assert len(rows) == 10
    assert all(row["score"] == "PASS" for row in rows)


def test_tagged_analysis_reports_all_and_tag_excluded_scores(tmp_path: Path) -> None:
    items = [make_item("n1", "names", "Maire", "Maire"),
             make_item("n2", "names", "Marta", "Marta"),
             make_item("n3", "names", "Marta2", "Marta2")]
    tags = tmp_path / "tags.jsonl"
    tags.write_text("\n".join([
        json.dumps({"item_id": "n1", "tag": "spelling_pronunciation_mismatch", "reason": "opaque spelling"}),
        json.dumps({"item_id": "n2", "tag": "spelling_pronunciation_mismatch", "reason": "proposed spelling", "proposed": True}),
    ]) + "\n", encoding="utf-8")
    scores = {"n1": 0.0, "n2": 0.5, "n3": 1.0}
    summary = tagged_item_summary(scores, items, tags)
    assert summary["all_items"]["names"] == 0.5
    assert summary["without_tagged_items"]["names"] == 1.0
    assert summary["tagged_items"]["names"] == 0.25
    confirmed_only = tagged_item_summary(scores, items, tags, include_proposed=False)
    assert confirmed_only["without_tagged_items"]["names"] == 0.75


def test_commercial_stubs_and_adapted_whisper_are_explicitly_unimplemented() -> None:
    from sfbench.systems.stubs import DeepgramSTT, ElevenLabsTTS

    for adapter, method in ((DeepgramTTS(), lambda obj: obj.synthesize("x", "v")),
                            (DeepgramSTT(), lambda obj: obj.transcribe("x.wav")),
                            (EdgeTTS(), lambda obj: obj.synthesize("x", "v")),
                            (ElevenLabsTTS(), lambda obj: obj.synthesize("x", "v")),
                            (ElevenLabsSTT(), lambda obj: obj.transcribe("x.wav"))):
        with pytest.raises(NotImplementedError, match="Terms of service must be checked"):
            method(adapter)
    adapted = AdaptedWhisperRecognizer({"checkpoint_path": "checkpoints/adapted"})
    assert adapted.checkpoint_path == Path("checkpoints/adapted")
    with pytest.raises(NotImplementedError, match="TODO"):
        adapted.transcribe("audio.wav")
