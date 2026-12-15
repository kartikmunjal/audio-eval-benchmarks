import json

import pytest

from sfbench.cli import main


def _write_items(path):
    rows = [
        {"id": "numbers-0001", "category": "numbers", "written": "Enter 42.", "target_span": "42",
         "value": "42", "accepted_spoken": ["forty-two"], "split": "dev", "source": "rule",
         "reviewed": True},
        {"id": "names-0001", "category": "names", "written": "The name is Ada Lovelace.",
         "target_span": "Ada Lovelace", "value": "Ada Lovelace", "accepted_spoken": ["Ada Lovelace"],
         "split": "dev", "source": "drafted", "reviewed": True},
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


@pytest.mark.parametrize("scorer", ["v1", "v2"])
def test_score_jsonl_writes_provenance_and_verdicts(tmp_path, capsys, scorer):
    items = tmp_path / "items.jsonl"
    transcripts = tmp_path / "transcripts.jsonl"
    output = tmp_path / "scores.jsonl"
    _write_items(items)
    transcripts.write_text(
        json.dumps({"item_id": "numbers-0001", "transcript": "Enter forty two."}) + "\n" +
        json.dumps({"item_id": "names-0001", "transcript": "The name is Ada Lovelace."}) + "\n",
        encoding="utf-8",
    )

    main(["score", str(transcripts), "--split", "dev", "--scorer", scorer,
          "--system-name", "example-asr", "--system-version", "1.2.3", "--seed", "7",
          "--items", str(items), "--output", str(output)])

    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["_meta"] is True
    assert rows[0]["system"] == {"name": "example-asr", "version": "1.2.3"}
    assert rows[0]["seed"] == "7"
    assert rows[0]["scorer"]["name"] == scorer
    assert rows[0]["item_set_fingerprint"] == rows[0]["items_sha256"]
    assert [row["pass"] for row in rows[1:]] == [True, True]
    assert "scored 2 items" in capsys.readouterr().err


def test_score_jsonl_refuses_incomplete_coverage(tmp_path):
    items = tmp_path / "items.jsonl"
    transcripts = tmp_path / "transcripts.jsonl"
    _write_items(items)
    transcripts.write_text(json.dumps({"item_id": "numbers-0001", "transcript": "42"}) + "\n",
                           encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        main(["score", str(transcripts), "--split", "dev", "--scorer", "v1",
              "--system-name", "example-asr", "--system-version", "1.2.3", "--items", str(items)])
    assert exc.value.code == 2
