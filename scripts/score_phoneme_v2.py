"""Speaker-disjoint v2 phoneme calibration and one-shot held-out validation."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sfbench.phoneme.folding import PHONE_FOLD_VERSION, minimum_variant_per, normalize_ipa
from sfbench.phoneme.recognizer import MODEL_ID, MODEL_REVISION, Wav2Vec2PhonemeRecognizer, package_version
from sfbench.phoneme.scoring import select_tau
from sfbench.items.pronunciations import load_cmudict
from sfbench.systems.local import WHISPER_MODEL, WHISPER_REVISION, WhisperSmallRecognizer
from sfbench.git_guard import ensure_clean_git_tree

MANIFEST = ROOT / "data/validation_audio_v2/manifest.jsonl"
CALIBRATION = ROOT / "results/validation/phoneme_v2_calibration.jsonl"
HELDOUT = ROOT / "results/validation/phoneme_v2_heldout.jsonl"
CONFIG = ROOT / "configs/phoneme_v2.yaml"
REPORT = ROOT / "results/validation/phoneme_v2.txt"
SEED = 20261211


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _fingerprint() -> str:
    return hashlib.sha256(MANIFEST.read_bytes()).hexdigest()


def _metadata(allowed_inventory: set[str]) -> dict:
    import torch
    return {
        "_meta": True, "validation_set_fingerprint": _fingerprint(),
        "git_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                                      capture_output=True, text=True).stdout.strip(),
        "systems": [
            {"name": MODEL_ID, "version": f"revision:{MODEL_REVISION};transformers:{package_version('transformers')};torch:{torch.__version__};inventory-mask:v2"},
            {"name": WHISPER_MODEL, "version": f"revision:{WHISPER_REVISION};transformers:{package_version('transformers')};decode:greedy;max_new_tokens:24"},
        ],
        "seed": SEED, "timestamp": datetime.now(timezone.utc).isoformat(),
        "phone_fold_version": PHONE_FOLD_VERSION,
        "folded_english_inventory": sorted(allowed_inventory),
        "folded_english_inventory_sha256": hashlib.sha256(
            "\n".join(sorted(allowed_inventory)).encode("utf-8")).hexdigest(),
    }


class RestrictedRecognizer(Wav2Vec2PhonemeRecognizer):
    def __init__(self, allowed: set[str]):
        super().__init__()
        self.allowed = allowed
        self.name = MODEL_ID + " (folded English inventory mask)"
        self.version += ";inventory-mask:v2"

    def transcribe(self, audio_path):
        return super().transcribe(audio_path, allowed_phones=self.allowed)


def _allowed_inventory(rows: list[dict]) -> set[str]:
    phones = set()
    # Build the complete folded English output inventory from the pinned US/UK
    # WikiPron files and CMUdict, rather than restricting to phones that happen
    # to occur in this particular sample.
    builder_spec = importlib.util.spec_from_file_location("phoneme_v1_builder", ROOT / "scripts/build_phoneme_validation.py")
    builder = importlib.util.module_from_spec(builder_spec)
    builder_spec.loader.exec_module(builder)
    for variants in builder.load_english_wikipron().values():
        for ipa in variants:
            phones.update(normalize_ipa(ipa))
    for variants in load_cmudict(ROOT / "data/external/cmudict/cmudict.dict").values():
        for ipa in variants:
            phones.update(normalize_ipa(ipa))
    if not phones:
        raise ValueError("v2 manifest has no folded English phone inventory")
    return phones


def score_split(split: str, output: Path) -> list[dict]:
    if output.exists():
        raise FileExistsError(f"{output} already exists; a v2 split may be run only once")
    manifest = _read(MANIFEST)
    selected = [row for row in manifest if row["split"] == split]
    if not selected:
        raise ValueError(f"v2 manifest contains no {split} rows")
    allowed = _allowed_inventory(manifest)
    recognizer = RestrictedRecognizer(allowed)
    result = []
    for row in selected:
        audio = ROOT / row["audio_path"]
        if hashlib.sha256(audio.read_bytes()).hexdigest() != row["audio_sha256"]:
            raise ValueError(f"audio SHA-256 mismatch: {row['file_name']}")
        hypothesis = recognizer.transcribe(audio)
        result.append({
            "word": row["word"], "split": split, "speaker": row["speaker"],
            "audio_file": row["file_name"], "source_group": row["positive_source_group"],
            "negative_word": row["negative_word"], "hypothesis_ipa": hypothesis,
            "positive_per": minimum_variant_per(hypothesis, row["positive_ipa_variants"]),
            "negative_per": minimum_variant_per(hypothesis, row["negative_ipa_variants"]),
        })
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join([json.dumps(_metadata(allowed))] + [json.dumps(row, ensure_ascii=False) for row in result]) + "\n", encoding="utf-8")
    print(f"Wrote {len(result)} {split} scores to {output.relative_to(ROOT)}")
    return result


def calibrate() -> float:
    if CONFIG.exists():
        raise FileExistsError(f"Threshold already frozen: {CONFIG}")
    rows = score_split("calibration", CALIBRATION)
    tau, balanced, positive, negative = select_tau(rows)
    sha = hashlib.sha256(CALIBRATION.read_bytes()).hexdigest()
    CONFIG.write_text(f"tau: {tau:.12g}\nphone_fold_version: {PHONE_FOLD_VERSION}\ncalibration_file: results/validation/phoneme_v2_calibration.jsonl\ncalibration_sha256: {sha}\nseed: {SEED}\nvalidation_set_fingerprint: {_fingerprint()}\n", encoding="utf-8")
    print(f"Calibration rows: {len(rows)}")
    print(f"Calibration speaker groups: {len({row['speaker'] for row in _read(MANIFEST) if row['split'] == 'calibration'})}")
    print(f"Selected tau: {tau:.12g}")
    print(f"Calibration balanced accuracy: {balanced:.6f}")
    print(f"Calibration positive accuracy: {positive:.6f}")
    print(f"Calibration negative accuracy: {negative:.6f}")
    print(f"Frozen configuration: {CONFIG.relative_to(ROOT)}")
    return tau


def validate_once() -> bool:
    if not CONFIG.exists():
        raise FileNotFoundError("calibrate and freeze configs/phoneme_v2.yaml before held-out evaluation")
    if HELDOUT.exists():
        raise FileExistsError(f"Held-out v2 evaluation already exists: {HELDOUT}")
    config = dict(line.split(": ", 1) for line in CONFIG.read_text().splitlines() if ": " in line)
    if hashlib.sha256(CALIBRATION.read_bytes()).hexdigest() != config["calibration_sha256"]:
        raise ValueError("v2 calibration scores changed after tau selection")
    rows = score_split("heldout", HELDOUT)
    tau = float(config["tau"])
    positive = sum(row["positive_per"] <= tau for row in rows)
    negative = sum(row["negative_per"] > tau for row in rows)
    p_acc, n_acc = positive / len(rows), negative / len(rows)
    meta = json.loads(HELDOUT.read_text(encoding="utf-8").splitlines()[0])
    lines = [
        "Phoneme validation v2: speaker-disjoint held-out split",
        f"Validation-set fingerprint: {_fingerprint()}",
        f"Git commit: {meta['git_commit']}",
        f"Systems: {meta['systems']}",
        f"Seed: {SEED}", f"Timestamp: {json.loads(HELDOUT.read_text().splitlines()[0])['timestamp']}",
        f"Phone fold version: {PHONE_FOLD_VERSION}", f"Tau (calibration only): {tau:.12g}",
        f"Folded English inventory size: {len(meta['folded_english_inventory'])}",
        f"Folded English inventory SHA-256: {meta['folded_english_inventory_sha256']}",
        f"Held-out positive accuracy: {positive}/{len(rows)} = {p_acc:.6f}",
        f"Held-out negative accuracy: {negative}/{len(rows)} = {n_acc:.6f}",
        "Exploratory PER by source group (mean minimum-variant PER on held-out positive recordings):",
        "| Source group | Tokens | Mean PER |", "| --- | ---: | ---: |",
    ]
    for group in ("wikipron only", "cmudict only", "both"):
        values = [r["positive_per"] for r in rows if r["source_group"] == group]
        lines.append(f"| {group} | {len(values)} | {sum(values)/len(values):.6f} |" if values else f"| {group} | 0 | n/a |")
    mistakes = []
    for row in rows:
        for kind in ("positive", "negative"):
            per = row[f"{kind}_per"]
            error = per - tau if kind == "positive" else tau - per
            if error >= 0:
                mistakes.append((error, kind, row, "ERROR"))
    mistakes.sort(key=lambda x: (-x[0], x[2]["word"], x[1]))
    if len(mistakes) < 10:
        for row in rows:
            for kind in ("positive", "negative"):
                entry = (abs(row[f"{kind}_per"] - tau), kind, row, "closest correct")
                if not any(x[2] is row and x[1] == kind for x in mistakes):
                    mistakes.append(entry)
        mistakes.sort(key=lambda x: (x[3] != "ERROR", -x[0], x[2]["word"], x[1]))
    lines.extend(["Ten worst errors (closest-to-threshold correct rows fill any shortfall):",
                  "| Word | Class | Source | Exploratory PER | Status | Hypothesis IPA |", "| --- | --- | --- | ---: | --- | --- |"])
    for _, kind, row, status in mistakes[:10]:
        lines.append(f"| {row['word']} | {kind} | {row['source_group']} | {row[f'{kind}_per']:.6f} | {status} | {row['hypothesis_ipa'].replace('|', r'\\|')} |")
    passed = p_acc >= .90 and n_acc >= .90
    lines += [f"Gate (both >= 0.90): {'PASS' if passed else 'FAIL'}", "",
              "Validity scope: exact-word matches from frozen Whisper-small were required, which excludes hard-to-recognize recordings."]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return passed


if __name__ == "__main__":
    ensure_clean_git_tree(root=ROOT)
    if len(sys.argv) != 2 or sys.argv[1] not in {"calibrate", "validate"}:
        raise SystemExit("usage: score_phoneme_v2.py calibrate|validate")
    if sys.argv[1] == "calibrate":
        calibrate()
    else:
        validate_once()
