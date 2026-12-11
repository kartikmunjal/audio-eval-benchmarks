"""Calibration and held-out validation for the phoneme recognizer."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from .folding import PHONE_FOLD_VERSION, minimum_variant_per
from .recognizer import MODEL_ID, MODEL_REVISION, Wav2Vec2PhonemeRecognizer, package_version

ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = ROOT / "data/validation_audio/manifest.jsonl"
CALIBRATION_PATH = ROOT / "results/validation/phoneme_calibration.jsonl"
HELDOUT_PATH = ROOT / "results/validation/phoneme_heldout.jsonl"
REPORT_PATH = ROOT / "results/validation/phoneme.txt"
CONFIG_PATH = ROOT / "configs/phoneme.yaml"
SEED = 20261209
SOURCE_LABELS = ("wikipron only", "cmudict only", "both")


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _manifest_fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _current_commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()


def _metadata(manifest: Path) -> dict:
    try:
        import torch
        torch_version = torch.__version__
    except ImportError:
        torch_version = "unavailable"
    return {
        "_meta": True,
        "item_set_fingerprint": _manifest_fingerprint(manifest),
        "git_commit": _current_commit(),
        "systems": [{"name": MODEL_ID,
                     "version": f"revision:{MODEL_REVISION};transformers:{package_version('transformers')};torch:{torch_version}"}],
        "seed": SEED,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "phone_fold_version": PHONE_FOLD_VERSION,
    }


def _source_per(variants: list[str], variant_sources: list[str], hypothesis: str, source: str) -> float | None:
    matching = [variant for variant, variant_source in zip(variants, variant_sources)
                if variant_source in {source, "both"}]
    return minimum_variant_per(hypothesis, matching) if matching else None


def score_split(
    split: str,
    output_path: Path,
    *,
    manifest_path: Path = MANIFEST_PATH,
    recognizer: Wav2Vec2PhonemeRecognizer | None = None,
) -> list[dict]:
    if split not in {"calibration", "heldout"}:
        raise ValueError(f"unsupported validation split: {split}")
    rows = _read_jsonl(manifest_path)
    selected = [row for row in rows if row["split"] == split]
    if not selected:
        raise ValueError(f"validation manifest has no {split} rows")
    recognizer = recognizer or Wav2Vec2PhonemeRecognizer()
    results: list[dict] = []
    for row in selected:
        audio_path = ROOT / row["audio_path"]
        if hashlib.sha256(audio_path.read_bytes()).hexdigest() != row["audio_sha256"]:
            raise ValueError(f"validation audio SHA-256 mismatch for {row['word']}")
        hypothesis = recognizer.transcribe(audio_path)
        positive_variants = row["positive_ipa_variants"]
        negative_variants = row["negative_ipa_variants"]
        positive_sources = row["positive_variant_sources"]
        negative_sources = row["negative_variant_sources"]
        results.append({
            "word": row["word"],
            "split": split,
            "audio_file": row["file_name"],
            "source_group": row["positive_source_group"],
            "negative_word": row["negative_word"],
            "hypothesis_ipa": hypothesis,
            "positive_per": minimum_variant_per(hypothesis, positive_variants),
            "negative_per": minimum_variant_per(hypothesis, negative_variants),
            "positive_per_wikipron": _source_per(positive_variants, positive_sources, hypothesis, "wikipron"),
            "positive_per_cmudict": _source_per(positive_variants, positive_sources, hypothesis, "cmudict"),
            "negative_per_wikipron": _source_per(negative_variants, negative_sources, hypothesis, "wikipron"),
            "negative_per_cmudict": _source_per(negative_variants, negative_sources, hypothesis, "cmudict"),
        })
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(_metadata(manifest_path), ensure_ascii=False) + "\n")
        for row in results:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    return results


def balanced_accuracy(rows: list[dict], tau: float) -> tuple[float, float, float]:
    positive_correct = sum(row["positive_per"] <= tau for row in rows)
    negative_correct = sum(row["negative_per"] > tau for row in rows)
    positive_accuracy = positive_correct / len(rows)
    negative_accuracy = negative_correct / len(rows)
    return (positive_accuracy + negative_accuracy) / 2, positive_accuracy, negative_accuracy


def select_tau(rows: list[dict]) -> tuple[float, float, float, float]:
    values = sorted({0.0, *(row["positive_per"] for row in rows), *(row["negative_per"] for row in rows)})
    candidates = set(values)
    candidates.update((left + right) / 2 for left, right in zip(values, values[1:]))
    scored = [(balanced_accuracy(rows, tau)[0], tau, *balanced_accuracy(rows, tau)[1:]) for tau in candidates]
    balanced, tau, positive, negative = max(scored, key=lambda result: (result[0], -result[1]))
    return tau, balanced, positive, negative


def calibrate() -> tuple[float, float, float, float]:
    if CONFIG_PATH.exists():
        raise FileExistsError(f"threshold is already frozen in {CONFIG_PATH}")
    rows = score_split("calibration", CALIBRATION_PATH)
    tau, balanced, positive, negative = select_tau(rows)
    calibration_sha = hashlib.sha256(CALIBRATION_PATH.read_bytes()).hexdigest()
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        f"tau: {tau:.12g}\n"
        f"phone_fold_version: {PHONE_FOLD_VERSION}\n"
        f"calibration_file: results/validation/phoneme_calibration.jsonl\n"
        f"calibration_sha256: {calibration_sha}\n"
        f"seed: {SEED}\n",
        encoding="utf-8",
    )
    print(f"Calibration rows: {len(rows)}")
    print(f"Selected tau: {tau:.12g}")
    print(f"Calibration balanced accuracy: {balanced:.6f}")
    print(f"Calibration positive accuracy: {positive:.6f}")
    print(f"Calibration negative accuracy: {negative:.6f}")
    print(f"Frozen threshold configuration: {CONFIG_PATH.relative_to(ROOT)}")
    return tau, balanced, positive, negative


def _read_config(config_path: Path = CONFIG_PATH) -> dict[str, str]:
    import re
    values = {}
    for key, value in re.findall(r"^([a-z0-9_]+):\s*(.*?)\s*$", config_path.read_text(encoding="utf-8"), re.M):
        values[key] = value
    if "tau" not in values or "calibration_sha256" not in values:
        raise ValueError(f"{config_path} is missing frozen tau or calibration hash")
    return values


def _read_tau(config_path: Path = CONFIG_PATH) -> float:
    try:
        return float(_read_config(config_path)["tau"])
    except ValueError as exc:
        raise ValueError(f"no numeric tau is frozen in {config_path}") from exc


def _mean(rows: list[dict], key: str) -> float | None:
    values = [row[key] for row in rows if row[key] is not None]
    return sum(values) / len(values) if values else None


def render_heldout_report(results_path: Path, output_path: Path = REPORT_PATH) -> str:
    result_lines = _read_jsonl(results_path)
    metadata, rows = result_lines[0], result_lines[1:]
    tau = _read_tau()
    positive_correct = sum(row["positive_per"] <= tau for row in rows)
    negative_correct = sum(row["negative_per"] > tau for row in rows)
    positive_accuracy = positive_correct / len(rows)
    negative_accuracy = negative_correct / len(rows)
    gate = positive_accuracy >= 0.90 and negative_accuracy >= 0.90
    lines = [
        "Phoneme validation: held-out split",
        f"Item-set fingerprint: {metadata['item_set_fingerprint']}",
        f"Git commit: {metadata['git_commit']}",
        f"Systems: {metadata['systems']}",
        f"Seed: {metadata['seed']}",
        f"Timestamp: {metadata['timestamp']}",
        f"Phone fold version: {metadata['phone_fold_version']}",
        f"Tau: {tau:.12g}",
        f"Positive accuracy: {positive_correct}/{len(rows)} = {positive_accuracy:.6f}",
        f"Negative accuracy: {negative_correct}/{len(rows)} = {negative_accuracy:.6f}",
        f"Gate (both >= 0.90): {'PASS' if gate else 'FAIL'}",
        "",
        "Exploratory PER by source group (mean minimum-variant PER on positive held-out recordings):",
        "| Source group | Tokens | Mean PER |",
        "| --- | ---: | ---: |",
    ]
    for source_group in SOURCE_LABELS:
        group = [row for row in rows if row["source_group"] == source_group]
        mean = _mean(group, "positive_per")
        lines.append(f"| {source_group} | {len(group)} | {mean:.6f} |" if mean is not None
                     else f"| {source_group} | 0 | n/a |")
    errors: list[tuple[float, str, dict, bool]] = []
    for row in rows:
        positive_wrong = row["positive_per"] > tau
        negative_wrong = row["negative_per"] <= tau
        if positive_wrong:
            errors.append((row["positive_per"] - tau, "positive", row, True))
        if negative_wrong:
            errors.append((tau - row["negative_per"], "negative", row, True))
    errors.sort(key=lambda entry: (-entry[0], entry[2]["word"], entry[1]))
    worst = errors[:10]
    if len(worst) < 10:
        near = []
        for row in rows:
            near.append((abs(row["positive_per"] - tau), "positive", row, False))
            near.append((abs(row["negative_per"] - tau), "negative", row, False))
        near.sort(key=lambda entry: (entry[0], entry[2]["word"], entry[1]))
        seen = {(entry[2]["word"], entry[1]) for entry in worst}
        for entry in near:
            if (entry[2]["word"], entry[1]) not in seen:
                worst.append(entry)
                seen.add((entry[2]["word"], entry[1]))
                if len(worst) == 10:
                    break
    lines.extend(["", "Ten worst errors (then closest-to-threshold correct examples if fewer than ten errors):",
                  "| Word | Class | Source | Exploratory PER | Status | Hypothesis IPA |",
                  "| --- | --- | --- | ---: | --- | --- |"])
    for _severity, example_class, row, wrong in worst:
        per = row[f"{example_class}_per"]
        status = "ERROR" if wrong else "closest correct"
        hypothesis = row["hypothesis_ipa"].replace("|", "\\|")
        lines.append(f"| {row['word']} | {example_class} | {row['source_group']} | {per:.6f} | {status} | {hypothesis} |")
    report = "\n".join(lines) + "\n"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    print(report, end="")
    return report


def validate() -> bool:
    config = _read_config()
    tau = float(config["tau"])
    calibration_lines = _read_jsonl(CALIBRATION_PATH)
    if calibration_lines[0]["_meta"] is not True:
        raise ValueError("calibration result file lacks metadata")
    actual_calibration_sha = hashlib.sha256(CALIBRATION_PATH.read_bytes()).hexdigest()
    if actual_calibration_sha != config["calibration_sha256"]:
        raise ValueError("calibration result file differs from the file used to freeze tau")
    if calibration_lines[0]["phone_fold_version"] != PHONE_FOLD_VERSION:
        raise ValueError("calibration results were generated with a different phone-fold version")
    results = score_split("heldout", HELDOUT_PATH)
    render_heldout_report(HELDOUT_PATH)
    return (
        sum(row["positive_per"] <= tau for row in results) / len(results) >= 0.90
        and sum(row["negative_per"] > tau for row in results) / len(results) >= 0.90
    )
