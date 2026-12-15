"""Amendment 12, step 4: scorer v1 must be byte-identical before and after scorer v2 is added."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("v1_dev_verdicts", ROOT / "scripts" / "v1_dev_verdicts.py")
v1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1)
GOLDEN = json.loads((ROOT / "tests" / "golden" / "v1_dev_verdicts.json").read_text(encoding="utf-8"))


def test_v1_verdicts_on_all_stored_dev_transcripts_are_byte_identical():
    data = v1.serialize()
    assert data.count(b"\n") == GOLDEN["verdict_rows"]
    assert v1.sha256_bytes(data) == GOLDEN["verdicts_sha256"]


def test_v1_parser_source_is_unchanged():
    import hashlib

    assert hashlib.sha256(v1.PARSER.read_bytes()).hexdigest() == GOLDEN["parser_py_sha256"]
