"""Print the preregistered Phase 1b ElevenLabs cost and allowance table.

This script is read-only. It counts characters in the committed item files and
sums duration metadata in the committed Phase 1 audio manifests. It makes no
network request and does not inspect an ElevenLabs account.
"""

from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
READ_DATE = "2026-12-15"
PRICING_URL = "https://elevenlabs.io/pricing/api"
TTS_USD_PER_1000_CHARS = Decimal("0.08")
SCRIBE_USD_PER_HOUR = Decimal("0.20")
ELEVEN_MINUTES_PER_1000_CHARS_ESTIMATE = Decimal("1")

SPLITS = {
    "dev": (ROOT / "data/items/dev.jsonl", 3),
    "test": (ROOT / "data/heldout/test.jsonl", 1),
    "natural": (ROOT / "data/heldout/natural_final.jsonl", 1),
}
MANIFESTS = {
    split: ROOT / f"results/raw/phase1_{split}/audio_manifest.jsonl"
    for split in SPLITS
}
HARVARD_PATH = ROOT / "data/sanity/harvard_lists_1_2.txt"
SANITY_REPORT_PATH = ROOT / "results/phase1/sanity_gate_gpu.txt"
PLAN_ALLOWANCES = {
    # API allowances shown for v4 TTS and batch Scribe on the pricing page.
    "Free": (10_000, 5 * 60),
    "Starter": (75_000, 30 * 60),
    "Creator": (275_000, 110 * 60),
    "Pro": (1_238_000, 495 * 60),
    "Scale": (3_738_000, 1495 * 60),
    "Business": (12_375_000, 4950 * 60),
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def money(value: Decimal) -> str:
    return f"${value.quantize(Decimal('0.0001'))}"


def main() -> None:
    print("Phase 1b ElevenLabs cost table")
    print(f"Pricing source: {PRICING_URL} (read {READ_DATE})")
    print("Rates: Eleven v4 $0.08/1,000 characters; batch Scribe v3 $0.20/hour, billed per second.")
    print("Eleven audio duration is not known before synthesis; estimate uses the pricing page's ~1 minute/1,000 characters.")
    print()
    print("| stage | items | samples | billed TTS chars | TTS cost | existing open audio to Scribe | existing Scribe cost | estimated Eleven audio to Scribe | estimated Eleven Scribe cost | projected stage total |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    totals = {"items": 0, "chars": 0, "existing_minutes": Decimal(0),
              "eleven_minutes": Decimal(0), "cost": Decimal(0)}

    harvard_sentences = []
    for line in HARVARD_PATH.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\d+\. (.+)$", line)
        if match:
            harvard_sentences.append(match.group(1))
    harvard_chars = sum(len(sentence) for sentence in harvard_sentences)
    sanity_text = SANITY_REPORT_PATH.read_text(encoding="utf-8")
    piper_section = sanity_text.split("## Piper en_US-lessac-medium: PASS", 1)[1].split("## Qwen3", 1)[0]
    piper_seconds = sum(Decimal(value) for value in
                        re.findall(r"^list\d+-\d+ \| .*? \| ([0-9.]+) /", piper_section, re.MULTILINE))
    gate_tts_cost = Decimal(harvard_chars) / 1000 * TTS_USD_PER_1000_CHARS
    gate_scribe_cost = piper_seconds / 3600 * SCRIBE_USD_PER_HOUR
    gate_cost = gate_tts_cost + gate_scribe_cost
    print(f"| sanity gate | {len(harvard_sentences)} | 1 | {harvard_chars:,} | {money(gate_tts_cost)} | "
          f"{piper_seconds / 60:.3f} min ({len(harvard_sentences)} clips) | {money(gate_scribe_cost)} | "
          f"0.000 min | {money(Decimal(0))} | {money(gate_cost)} |")
    totals["items"] += len(harvard_sentences)
    totals["chars"] += harvard_chars
    totals["existing_minutes"] += piper_seconds / 60
    totals["cost"] += gate_cost
    for split, (items_path, samples) in SPLITS.items():
        items = read_jsonl(items_path)
        one_sample_chars = sum(len(item["written"]) for item in items)
        billed_chars = one_sample_chars * samples
        tts_cost = Decimal(billed_chars) / 1000 * TTS_USD_PER_1000_CHARS

        manifest = read_jsonl(MANIFESTS[split])
        eligible = [row for row in manifest if not row.get("babble") and not row.get("error")
                    and row.get("duration") is not None]
        existing_seconds = sum((Decimal(str(row["duration"])) for row in eligible), Decimal(0))
        existing_minutes = existing_seconds / 60
        existing_scribe_cost = existing_seconds / 3600 * SCRIBE_USD_PER_HOUR

        eleven_minutes = Decimal(billed_chars) / 1000 * ELEVEN_MINUTES_PER_1000_CHARS_ESTIMATE
        eleven_scribe_cost = eleven_minutes / 60 * SCRIBE_USD_PER_HOUR
        split_total = tts_cost + existing_scribe_cost + eleven_scribe_cost
        print(f"| {split} | {len(items)} | {samples} | {billed_chars:,} | {money(tts_cost)} | "
              f"{existing_minutes:.3f} min ({len(eligible)} clips) | {money(existing_scribe_cost)} | "
              f"{eleven_minutes:.3f} min | {money(eleven_scribe_cost)} | {money(split_total)} |")
        totals["chars"] += billed_chars
        totals["items"] += len(items)
        totals["existing_minutes"] += existing_minutes
        totals["eleven_minutes"] += eleven_minutes
        totals["cost"] += split_total

    print(f"| total | {totals['items']} | | {totals['chars']:,} | | {totals['existing_minutes']:.3f} min | | "
          f"{totals['eleven_minutes']:.3f} min | | {money(totals['cost'])} |")
    print()
    print("Existing-audio detail (the gate includes Piper Harvard audio; benchmark babble clips are not sent to Scribe):")
    print(f"- sanity gate: piper {piper_seconds / 60:.3f} min/{len(harvard_sentences)} clips")
    for split, path in MANIFESTS.items():
        rows = read_jsonl(path)
        details = []
        for tts in ("piper", "qwen3-tts"):
            system_rows = [row for row in rows if row["tts"] == tts]
            eligible = [row for row in system_rows if not row.get("babble") and not row.get("error")
                        and row.get("duration") is not None]
            minutes = sum((Decimal(str(row["duration"])) for row in eligible), Decimal(0)) / 60
            excluded = len(system_rows) - len(eligible)
            details.append(f"{tts} {minutes:.3f} min/{len(eligible)} clips ({excluded} excluded)")
        print(f"- {split}: " + "; ".join(details))

    print()
    print("Public self-serve API allowances; selected account plan is not known:")
    print("| plan | v4 TTS characters | batch Scribe minutes |")
    print("|---|---:|---:|")
    for plan, (characters, minutes) in PLAN_ALLOWANCES.items():
        print(f"| {plan} | {characters:,} | {minutes:,} |")
    print(f"Planned usage before retries: {totals['chars']:,} TTS characters and "
          f"{totals['existing_minutes'] + totals['eleven_minutes']:.3f} Scribe minutes.")


if __name__ == "__main__":
    main()
