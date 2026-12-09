"""Item schema and JSONL serialization helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, ClassVar, Iterable


@dataclass(frozen=True, slots=True)
class Item:
    """A single benchmark candidate and its canonical spoken-form target."""

    CATEGORIES: ClassVar[frozenset[str]] = frozenset(
        {"names", "domain_terms", "numbers", "dates_times", "currency", "phone_id_acronym"}
    )
    SOURCES: ClassVar[frozenset[str]] = frozenset({"rule", "drafted"})

    id: str
    category: str
    written: str
    target_span: str
    value: str
    accepted_spoken: list[str]
    split: str | None = None
    source: str = "rule"
    reviewed: bool = False

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("id must not be empty")
        if self.category not in self.CATEGORIES:
            raise ValueError(f"unknown category: {self.category}")
        if not self.written.strip():
            raise ValueError("written must not be empty")
        if not self.target_span or self.target_span not in self.written:
            raise ValueError("target_span must be a non-empty substring of written")
        if not self.value.strip():
            raise ValueError("value must not be empty")
        if not isinstance(self.accepted_spoken, list) or not self.accepted_spoken:
            raise ValueError("accepted_spoken must be a non-empty list")
        if any(not isinstance(form, str) or not form.strip() for form in self.accepted_spoken):
            raise ValueError("accepted_spoken entries must be non-empty strings")
        if self.split not in {None, "dev", "test"}:
            raise ValueError("split must be dev, test, or None")
        if self.source not in self.SOURCES:
            raise ValueError(f"source must be one of {sorted(self.SOURCES)}")
        if not isinstance(self.reviewed, bool):
            raise ValueError("reviewed must be a boolean")

    @classmethod
    def from_dict(cls, row: dict[str, Any]) -> Item:
        expected = {"id", "category", "written", "target_span", "value", "accepted_spoken", "split", "source", "reviewed"}
        missing = expected - row.keys()
        extra = row.keys() - expected
        if missing or extra:
            raise ValueError(f"JSONL fields mismatch; missing={sorted(missing)}, extra={sorted(extra)}")
        return cls(**row)


def read_jsonl(path: str | Path) -> list[Item]:
    """Read and validate item records from a JSONL file."""
    items: list[Item] = []
    with Path(path).open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("each JSONL row must be an object")
                items.append(Item.from_dict(row))
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return items


def write_jsonl(items: Iterable[Item], path: str | Path) -> None:
    """Write item records as UTF-8 JSONL in schema field order."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as stream:
        for item in items:
            stream.write(json.dumps(asdict(item), ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")
