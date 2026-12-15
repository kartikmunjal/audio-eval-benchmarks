"""Apply verified rater adjudications and create the reviewed natural split."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from sfbench.items.natural_labels import parse_natural_target
from sfbench.items.schema import Item, read_jsonl
from scripts.natural_rater_agreement import value_is_valid, normalize_value

SOURCE = ROOT / "data/heldout/natural.jsonl"
OUTPUT = ROOT / "data/heldout/natural_final.jsonl"
PROVENANCE = ROOT / "results/validation/natural_final.meta.json"
DECISIONS = ROOT / "data/handchecks/natural_adjudication_decisions.jsonl"
QUEUE = ROOT / "data/handchecks/natural_adjudication.jsonl"
DECISIONS_SHA256 = "fbbb10802fe8d2509389115a36a852e0ebbdcafffb8c204ee0e168b38999ffd8"
CATEGORIES = ("numbers", "dates_times", "currency", "phone_id_acronym", "names", "domain_terms")
EXPECTED_COUNTS = {
    "numbers": 50,
    "dates_times": 58,
    "currency": 56,
    "phone_id_acronym": 50,
    "names": 60,
    "domain_terms": 35,
}
SEED = 20261209
A6_RULE_BREAK_IDS = {
    "natural-numbers-0024", "natural-numbers-0029", "natural-numbers-0035",
    "natural-numbers-0052", "natural-numbers-0057", "natural-currency-0006",
    "natural-currency-0008", "natural-currency-0027", "natural-phone_id_acronym-0005",
    "natural-phone_id_acronym-0017", "natural-phone_id_acronym-0035",
}


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_adjudications() -> tuple[dict[str, dict], dict[str, dict]]:
    digest = hashlib.sha256(DECISIONS.read_bytes()).hexdigest()
    if digest != DECISIONS_SHA256:
        raise SystemExit(f"Decision SHA-256 mismatch: expected {DECISIONS_SHA256}; found {digest}")
    queue_rows = [row for row in _read_jsonl(QUEUE) if not row.get("_meta")]
    decision_rows = _read_jsonl(DECISIONS)
    queued = {row["item_id"]: row for row in queue_rows}
    decisions = {row["item_id"]: row for row in decision_rows}
    problems = []
    if len(queue_rows) != 151 or len(queued) != 151:
        problems.append(f"expected 151 distinct queued items, found {len(queued)}")
    if len(decision_rows) != 151 or len(decisions) != 151:
        problems.append(f"expected 151 distinct decisions, found {len(decisions)}")
    if set(queued) != set(decisions):
        problems.append(f"decision IDs mismatch: missing={len(set(queued) - set(decisions))}, "
                        f"extra={len(set(decisions) - set(queued))}")
    action_counts = Counter(row.get("decision") for row in decision_rows)
    expected_actions = Counter({"accept": 120, "fix": 5, "exclude": 26})
    if action_counts != expected_actions:
        problems.append(f"expected decisions {dict(expected_actions)}, found {dict(action_counts)}")
    for item_id, decision in decisions.items():
        action = decision.get("decision")
        if action not in {"accept", "fix", "exclude"}:
            problems.append(f"{item_id}: invalid decision {action!r}")
            continue
        if action in {"accept", "fix"}:
            category = decision.get("category")
            if category not in Item.CATEGORIES:
                problems.append(f"{item_id}: invalid final category {category!r}")
            elif not value_is_valid(category, decision.get("value")):
                problems.append(f"{item_id}: invalid {category} value {decision.get('value')!r}")
        if action == "fix":
            span = decision.get("span")
            if not isinstance(span, str) or not span or span not in queued[item_id]["sentence"]:
                problems.append(f"{item_id}: fixed span is not in its queued sentence")
    if problems:
        raise SystemExit("Adjudication validation failed:\n" + "\n".join(problems))
    return queued, decisions


def _accepted_spoken(original: dict, category: str, span: str, value: str) -> list[str]:
    if (category == original["category"] and span == original["target_span"] and
            normalize_value(category, value) == normalize_value(original["category"], original["value"])):
        return list(original["accepted_spoken"])
    if category in {"names", "domain_terms"}:
        raise ValueError(f"cannot regenerate pronunciation source for {category} span {span!r}")
    if category == "currency" and value.endswith(" CNY") and span.casefold().endswith(" yuan"):
        amount = span[:-len("yuan")].strip()
        parsed_number = parse_natural_target("numbers", amount)
        if parsed_number is None or parsed_number[0] + " CNY" != value:
            raise ValueError(f"cannot normalize CNY adjudication: {span!r} -> {value!r}")
        return [spoken + " yuan" for spoken in parsed_number[1]]
    parsed = parse_natural_target(category, span)
    if parsed is None or normalize_value(category, parsed[0]) != normalize_value(category, value):
        raise ValueError(f"cannot regenerate accepted spoken forms for {category} {span!r} -> {value!r}")
    return parsed[1]


def build_final_rows(source_items: list[Item], decisions: dict[str, dict]) -> list[dict]:
    final_rows = []
    seen = set()
    for item in source_items:
        if item.reviewed:
            raise ValueError(f"refusing to edit already reviewed source item {item.id}")
        original = asdict(item)
        if item.id in seen:
            raise ValueError(f"duplicate source item id {item.id}")
        seen.add(item.id)
        decision = decisions.get(item.id)
        if decision is None:
            original["reviewed"] = True
            original["label_source"] = "unanimous"
            Item.from_dict(original)
            final_rows.append(original)
            continue
        action = decision["decision"]
        if action == "exclude":
            continue
        category = decision["category"]
        span = decision.get("span", item.target_span)
        value = decision["value"]
        updated = dict(original)
        updated.update({
            "category": category,
            "target_span": span,
            "value": value,
            "accepted_spoken": _accepted_spoken(original, category, span, value),
            "reviewed": True,
            "label_source": "adjudicated",
        })
        # Validate the final reviewed natural item against the extended schema.
        Item.from_dict(updated)
        final_rows.append(updated)
    if set(decisions) - seen:
        raise ValueError("adjudication references source items absent from natural.jsonl")
    expected = 184 + sum(decision["decision"] in {"accept", "fix"}
                         for decision in decisions.values())
    if len(final_rows) != expected:
        raise ValueError(f"final set count mismatch: expected {expected}, found {len(final_rows)}")
    return final_rows


def main() -> None:
    queued, decisions = validate_adjudications()
    source_items = read_jsonl(SOURCE)
    unanimous_count = len(source_items) - len(decisions)
    if unanimous_count != 184:
        raise SystemExit(f"Expected 184 unanimous items, found {unanimous_count}; output not written.")
    rows = build_final_rows(source_items, decisions)
    counts = Counter(row["category"] for row in rows)
    print(f"Final natural item count: {len(rows)}")
    for category in CATEGORIES:
        print(f"Final {category}: {counts[category]}")
    assert len(rows) == 309, f"expected 309 final items, found {len(rows)}; output not written"
    assert {category: counts[category] for category in CATEGORIES} == EXPECTED_COUNTS, (
        f"natural category counts differ: expected {EXPECTED_COUNTS}, "
        f"found {dict(counts)}; output not written"
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                               for row in rows), encoding="utf-8")
    print(f"Label source counts: {dict(Counter(row['label_source'] for row in rows))}")
    print(f"Adjudication exclusions: {sum(d['decision'] == 'exclude' for d in decisions.values())}")
    print(f"Amendment 6 rule violations caught at adjudication: {len(A6_RULE_BREAK_IDS)} "
          f"({', '.join(sorted(A6_RULE_BREAK_IDS))})")

    fingerprint = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    git_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                                capture_output=True, text=True).stdout.strip()
    metadata = {
        "item_set_fingerprint": fingerprint,
        "git_commit": git_commit,
        "systems": [{"name": "sfbench natural adjudication finalizer", "version": "project code"}],
        "seed": SEED,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    PROVENANCE.parent.mkdir(parents=True, exist_ok=True)
    PROVENANCE.write_text(json.dumps(metadata, ensure_ascii=False, sort_keys=True) + "\n",
                          encoding="utf-8")


if __name__ == "__main__":
    main()
