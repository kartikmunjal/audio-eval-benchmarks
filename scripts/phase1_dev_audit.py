"""Dev error audit (no rescoring, no scorer change): writes two files from the stored stage B outputs.

results/phase1/dev_failure_audit.csv
    For each TTS x category (all six), 10 sample-0 items whose all-families verdict is FAIL, drawn at random
    with seed 20261214 (all failing items if fewer than 10). "All-families verdict FAIL" means the item is
    not clean in the dev report: at least one family fails (babble and synthesis errors fail every family).
    Candidates are sorted by item id, one numpy default_rng(20261214) is advanced through the cells in the
    order piper then qwen3-tts, categories in report order, rng.choice(n, 10, replace=False); rows are then
    sorted by item id within a cell.

results/phase1/dev_encoding_check.txt
    For every currency and phone_id_acronym dev item, the text string handed to each TTS compared byte for byte
    (UTF-8) with the stored written sentence. The stage B manifests do not record the text passed, so it is
    reconstructed by calling the real PiperTTS.synthesize and Qwen3TTSTTS.synthesize with only the final
    engine call replaced by a recorder (subprocess.run for Piper, generate_voice_clone for Qwen3-TTS).
    Nothing is synthesized and no audio is produced.

Scores come from the stored transcripts with sfbench.normalize.parser.score_transcript (unchanged).
Requires a clean git tree and a complete run.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import unicodedata

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import read_jsonl
from sfbench.normalize.parser import score_transcript
from sfbench.phase1 import (
    FAMILIES, HELD_OUT_CATEGORY, PRIMARY_CATEGORIES, RECOGNIZERS, attribution, family_fails, git_dirty,
    piper_binary, runtime_line, source_commit,
)

AUDIT_SEED = 20261214
PER_CELL = 10
TTS_NAMES = ("piper", "qwen3-tts")
CATEGORIES = PRIMARY_CATEGORIES + (HELD_OUT_CATEGORY,)


def rows_of(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def capture_texts(items) -> dict[str, dict[str, str]]:
    """Return {tts: {item_id: text actually handed to the engine}} using the real synthesize code paths."""
    import subprocess

    from sfbench.systems import local, phase1a

    captured: dict[str, dict[str, str]] = {"piper": {}, "qwen3-tts": {}}

    piper = local.PiperTTS(binary=piper_binary(ROOT))
    real_run = subprocess.run
    holder: dict[str, object] = {}

    def fake_run(command, **kwargs):
        holder["input"] = kwargs["input"]
        holder["text_mode"] = kwargs.get("text")
        holder["encoding"] = kwargs.get("encoding")
        Path(command[command.index("--output_file") + 1]).write_bytes(b"x")  # so synthesize() returns
        return subprocess.CompletedProcess(command, 0, "", "")

    local.subprocess.run = fake_run
    try:
        for item in items:
            path = piper.synthesize(item.written, "default")
            Path(path).unlink(missing_ok=True)
            text = holder["input"]
            assert holder["text_mode"] is True and holder["encoding"] == "utf-8"
            captured["piper"][item.id] = text
    finally:
        local.subprocess.run = real_run

    class StubModel:
        def generate_voice_clone(self, *, text, **kwargs):
            holder["qwen_text"] = text
            return [np.zeros(8, dtype=np.float32)], 24000

    qwen = phase1a.Qwen3TTSTTS()
    qwen._model = StubModel()
    for item in items:
        path = qwen.synthesize(item.written, "default", seed=AUDIT_SEED)
        Path(path).unlink(missing_ok=True)
        captured["qwen3-tts"][item.id] = holder["qwen_text"]
    return captured


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", default="phase1_dev")
    parser.add_argument("--out-dir", default=str(ROOT / "results" / "phase1"))
    args = parser.parse_args()
    ensure_clean_git_tree(root=ROOT)
    start_commit, start_dirty = source_commit(ROOT), git_dirty(ROOT)  # before any output is written
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw = ROOT / "results" / "raw" / args.run_dir
    items = sorted(read_jsonl(ROOT / "data" / "items" / "dev.jsonl"), key=lambda item: item.id)
    by_cat = {c: [i for i in items if i.category == c] for c in CATEGORIES}
    clips = {}
    for row in rows_of(raw / "audio_manifest.jsonl"):
        key = (row["tts"], row["sample"], row["item_id"])
        if row["error"] is None or key not in clips or clips[key]["error"] is not None:
            clips[key] = row
    recs = {}
    for row in rows_of(raw / "recognitions.jsonl"):
        key = (row["tts"], row["sample"], row["item_id"], row["recognizer"])
        if row["error"] is None or key not in recs or recs[key]["error"] is not None:
            recs[key] = row

    def failed_clip(tts: str, item_id: str) -> bool:
        row = clips[(tts, 0, item_id)]
        return row["error"] is not None or bool(row["babble"])

    def passed(tts: str, item, rec: str) -> bool:
        if failed_clip(tts, item.id):
            return False
        row = recs[(tts, 0, item.id, rec)]
        return row["error"] is None and bool(score_transcript(row["transcript"], item))

    def family_fail(tts: str, item, family: str) -> bool:
        return family_fails([passed(tts, item, rec) for rec in FAMILIES[family]])

    def verdict(tts: str, item) -> str:
        return attribution({fam: family_fail(tts, item, fam) for fam in FAMILIES})

    texts = capture_texts(items)

    # ---- 1. failure audit CSV ----
    rng = np.random.default_rng(AUDIT_SEED)
    csv_path = out_dir / "dev_failure_audit.csv"
    columns = ["tts", "item_id", "category", "written", "target_span", "value", "tts_input_repr",
               "whisper_small_transcript", "moonshine_transcript", "whisper_family_verdict",
               "moonshine_family_verdict", "attribution", "babble", "cell_failures", "cell_items"]
    counts = {}
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        for tts in TTS_NAMES:
            for cat in CATEGORIES:
                failing = [i for i in by_cat[cat] if verdict(tts, i) != "clean"]
                if len(failing) > PER_CELL:
                    chosen = sorted(rng.choice(len(failing), PER_CELL, replace=False))
                    picked = [failing[k] for k in chosen]
                else:
                    picked = failing
                counts[(tts, cat)] = (len(picked), len(failing), len(by_cat[cat]))
                for item in picked:
                    babble = bool(clips[(tts, 0, item.id)]["babble"])

                    def transcript(rec: str) -> str:
                        if failed_clip(tts, item.id):
                            return "[not decoded: babble]" if babble else "[synthesis error]"
                        return recs[(tts, 0, item.id, rec)]["transcript"]

                    writer.writerow([
                        tts, item.id, cat, item.written, item.target_span, item.value, repr(texts[tts][item.id]),
                        transcript("whisper-small"), transcript("moonshine-base"),
                        "FAIL" if family_fail(tts, item, "whisper") else "PASS",
                        "FAIL" if family_fail(tts, item, "moonshine") else "PASS",
                        verdict(tts, item), "yes" if babble else "no", len(failing), len(by_cat[cat]),
                    ])

    # ---- 2. encoding check ----
    lines: list[str] = []
    w = lines.append
    w("Dev encoding check: text handed to each TTS versus the stored written sentence")
    w("Scope: every currency and phone_id_acronym item in data/items/dev.jsonl; both TTS systems.")
    w("Method: the real PiperTTS.synthesize and Qwen3TTSTTS.synthesize are called with only the final engine call "
      "replaced by a recorder. The stage B manifests did not record the text passed, so this is a reconstruction of "
      "the code path, not a read-back of the run. Comparison is on UTF-8 bytes.")
    w("Piper: the recorded value is the str given to subprocess.run(input=...) with text=True, encoding='utf-8'. "
      "Python text mode on Windows would also turn each LF into CRLF; the check below counts LF and CR characters "
      "in these items.")
    w("Not covered: how the Piper child process decodes its stdin and how each engine's own front end treats the "
      "characters after they are received. The run set PYTHONUTF8=1 for the driver and its children.")
    w(f"Git commit: {start_commit}; git dirty at start: {'yes' if start_dirty else 'no'}")
    w(f"Runtime: {runtime_line()}")
    w(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    w("")
    target_items = [i for i in items if i.category in {"currency", HELD_OUT_CATEGORY}]
    newline_items = [i.id for i in target_items if "\n" in i.written or "\r" in i.written]
    w(f"Items checked: {len(target_items)} ({sum(i.category == 'currency' for i in target_items)} currency, "
      f"{sum(i.category == HELD_OUT_CATEGORY for i in target_items)} {HELD_OUT_CATEGORY}); "
      f"items containing LF or CR: {len(newline_items)}")
    for tts in TTS_NAMES:
        diffs = []
        for item in target_items:
            sent = texts[tts][item.id]
            if sent.encode("utf-8") != item.written.encode("utf-8"):
                diffs.append(item)
        w(f"{tts}: {len(diffs)} of {len(target_items)} items differ from the stored written sentence "
          f"(currency {sum(i.category == 'currency' for i in diffs)}, "
          f"{HELD_OUT_CATEGORY} {sum(i.category == HELD_OUT_CATEGORY for i in diffs)})")
        for item in diffs:
            w(f"  {item.id}: stored {item.written!r} | passed {texts[tts][item.id]!r}")
            w(f"    stored bytes {item.written.encode('utf-8').hex()}")
            w(f"    passed bytes {texts[tts][item.id].encode('utf-8').hex()}")
    w("")
    w("Non-ASCII characters present in the checked items (these are the characters an encoding fault could change):")
    seen: dict[str, list[str]] = {}
    for item in target_items:
        for ch in item.written:
            if ord(ch) > 127:
                seen.setdefault(ch, []).append(item.id)
    if not seen:
        w("  none")
    for ch, ids in sorted(seen.items(), key=lambda kv: ord(kv[0])):
        w(f"  U+{ord(ch):04X} {unicodedata.name(ch, '?')} {ch!r}: {len(ids)} items; utf-8 {ch.encode('utf-8').hex()}")
    w("")
    w("Control or non-printing characters in the checked items: "
      + (", ".join(i.id for i in target_items if any(unicodedata.category(c).startswith("C") for c in i.written))
         or "none"))
    (out_dir / "dev_encoding_check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print(f"wrote {csv_path} and dev_encoding_check.txt")
    for (tts, cat), (n_picked, n_fail, n) in counts.items():
        print(f"  {tts} {cat}: picked {n_picked} of {n_fail} failing ({n} items)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
