"""Append descriptive diagnostics for the frozen v1 phoneme validation."""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sfbench.git_guard import ensure_clean_git_tree


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def render() -> str:
    manifest = read(ROOT / "data/validation_audio/manifest.jsonl")
    calibration = read(ROOT / "results/validation/phoneme_calibration.jsonl")[1:]
    heldout = read(ROOT / "results/validation/phoneme_heldout.jsonl")[1:]
    by_file = {row["file_name"]: row for row in manifest}
    tau = 0.125
    pos = sum(row["positive_per"] <= tau for row in calibration)
    neg = sum(row["negative_per"] > tau for row in calibration)
    tone = [row for row in calibration + heldout if re.search(r"[0-9]", row["hypothesis_ipa"])]
    positives = calibration + heldout
    odd = []
    counts = {"initialisms": 0, "abbreviations": 0, "all-caps": 0, "single letters": 0}
    for row in positives:
        word = row["word"]
        initialism = len(word) > 1 and word.isalpha() and word.isupper()
        abbreviation = bool(re.search(r"(?:\.|\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr)\.?$)", word))
        all_caps = len(word) > 1 and word.isalpha() and word.isupper()
        single = len(word) == 1 and word.isalpha()
        flags = {"initialisms": initialism, "abbreviations": abbreviation,
                 "all-caps": all_caps, "single letters": single}
        for key, flag in flags.items():
            counts[key] += int(flag)
        if any(flags.values()):
            odd.append(row)
    groups: dict[str, list[float]] = defaultdict(list)
    for row in positives:
        groups[row["source_group"]].append(row["positive_per"])
    lines = [
        "## v1 diagnostics",
        "",
        "Descriptive diagnostics use the frozen v1 calibration and held-out result rows; v1 was not rescored.",
        f"Calibration positive accuracy at tau 0.125: {pos}/{len(calibration)} = {pos / len(calibration):.6f}",
        f"Calibration negative accuracy at tau 0.125: {neg}/{len(calibration)} = {neg / len(calibration):.6f}",
        f"V1 positives with tone digits in hypothesis IPA: {len(tone)}/{len(positives)}",
        "Tone-digit file language metadata: " + ("; ".join(
            f'{row["audio_file"]}: {by_file.get(row["audio_file"], {}).get("language", "missing from v1 manifest")}'
            for row in tone) if tone else "none"),
        "V1 positive label-form counts (categories can overlap): " + ", ".join(f"{k}={v}" for k, v in counts.items()),
        f"V1 positives in any listed form category: {len(odd)}/{len(positives)}",
        "Label-form examples: " + (", ".join(row["word"] for row in odd) if odd else "none"),
        "PER distribution by source group (all v1 positive recordings; linear-interpolated quartiles):",
        "| Source group | n | Q1 | Median | Q3 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for group in ("wikipron only", "cmudict only", "both"):
        values = sorted(groups[group])
        if not values:
            lines.append(f"| {group} | 0 | n/a | n/a | n/a |")
            continue
        def quantile(p: float) -> float:
            index = (len(values) - 1) * p
            lower = int(index)
            upper = min(lower + 1, len(values) - 1)
            return values[lower] + (values[upper] - values[lower]) * (index - lower)
        lines.append(f"| {group} | {len(values)} | {quantile(.25):.6f} | {quantile(.5):.6f} | {quantile(.75):.6f} |")
    lines.extend(["", "Metadata note: the v1 manifest has no language field; filename dialect tags (en-us/en-uk) are not a substitute for file language metadata."])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ensure_clean_git_tree(root=ROOT)
    report = render()
    path = ROOT / "results/validation/phoneme.txt"
    existing = path.read_text(encoding="utf-8")
    existing = re.sub(r"Item-set fingerprint:", "Validation-set fingerprint:", existing)
    existing = re.sub(r"\n## v1 diagnostics\n[\s\S]*$", "\n", existing)
    path.write_text(existing.rstrip() + "\n\n" + report, encoding="utf-8")
    print(report, end="")
