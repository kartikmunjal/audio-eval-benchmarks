"""The Amendment 10.2 rewrites used only by the exploratory sensitivity analysis in the final reports."""

import importlib.util
from pathlib import Path
import re

from sfbench.items.schema import read_jsonl
from sfbench.normalize.parser import score_transcript

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("phase1_final_report", ROOT / "scripts" / "phase1_final_report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)
ITEMS = read_jsonl(ROOT / "data" / "items" / "dev.jsonl")


def test_rs_rewrite_turns_a_false_fail_into_a_pass_and_never_touches_other_text():
    item = next(i for i in ITEMS if i.category == "currency" and i.value.endswith("INR"))
    spoken = item.written.replace("₹", "Rs ")
    assert not score_transcript(spoken, item)  # the scorer's known false fail, unchanged
    assert score_transcript(report.rs_as_rupee_sign(spoken), item)
    assert report.rs_as_rupee_sign("Rs is a word and so is Rsvp") == "Rs is a word and so is Rsvp"


def test_twelve_hour_rewrite_adds_minutes_only_when_missing():
    item = next(i for i in ITEMS if i.category == "dates_times" and i.target_span == "9:00 PM")
    spoken = item.written.replace("9:00 PM", "9 p.m.")
    assert not score_transcript(spoken, item)
    assert score_transcript(report.time_with_minutes(spoken), item)
    assert report.time_with_minutes("at 9:30 p.m. today") == "at 9:30 p.m. today"
    assert report.time_with_minutes("the 19 pm") == "the 19 pm"


def test_all_numeric_date_pattern():
    assert report.ALL_NUMERIC_DATE.match("01/07/2025")
    assert report.ALL_NUMERIC_DATE.match("2025-07-01")
    assert not report.ALL_NUMERIC_DATE.match("July 1, 2025")
