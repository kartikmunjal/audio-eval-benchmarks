"""v1 verdicts on every stored dev transcript, serialized deterministically. Used by tests/test_scorer_v1_unchanged.py.

Prints the sha256 of the serialization. The golden value in tests/golden/v1_dev_verdicts.json was recorded before
any scorer v2 code existed (Amendment 12, step 4); v1 must keep producing it byte for byte.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from sfbench.items.schema import read_jsonl
from sfbench.normalize.parser import score_transcript

RAW = ROOT / "results" / "raw" / "phase1_dev" / "recognitions.jsonl"
DEV = ROOT / "data" / "items" / "dev.jsonl"
PARSER = ROOT / "src" / "sfbench" / "normalize" / "parser.py"


def serialize() -> bytes:
    items = {item.id: item for item in read_jsonl(DEV)}
    rows = []
    with RAW.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                row = json.loads(line)
                if row["error"] is None:
                    rows.append(row)
    rows.sort(key=lambda r: (r["tts"], r["sample"], r["item_id"], r["recognizer"]))
    out = [json.dumps([r["tts"], r["sample"], r["item_id"], r["recognizer"],
                       bool(score_transcript(r["transcript"], items[r["item_id"]]))], separators=(",", ":"))
           for r in rows]
    return ("\n".join(out) + "\n").encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    data = serialize()
    print(json.dumps({"verdict_rows": data.count(b"\n"), "verdicts_sha256": sha256_bytes(data),
                      "parser_py_sha256": hashlib.sha256(PARSER.read_bytes()).hexdigest()}))
