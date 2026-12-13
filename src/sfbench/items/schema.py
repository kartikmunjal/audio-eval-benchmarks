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
    SOURCES: ClassVar[frozenset[str]] = frozenset({"rule", "drafted", "wikipedia"})

    id: str
    category: str
    written: str
    target_span: str
    value: str
    accepted_spoken: list[str]
    split: str | None = None
    source: str = "rule"
    reviewed: bool = False
    article_title: str | None = None
    revision_id: str | None = None
    label_source: str | None = None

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
        if self.split not in {None, "dev", "test", "natural"}:
            raise ValueError("split must be dev, test, natural, or None")
        if self.source not in self.SOURCES:
            raise ValueError(f"source must be one of {sorted(self.SOURCES)}")
        if not isinstance(self.reviewed, bool):
            raise ValueError("reviewed must be a boolean")
        if self.split == "natural":
            if self.source != "wikipedia" or not self.article_title or not self.revision_id:
                raise ValueError("natural items require Wikipedia source, article title, and revision id")
            if self.reviewed and self.label_source not in {"unanimous", "adjudicated"}:
                raise ValueError("reviewed natural items require unanimous or adjudicated label source")
            if not self.reviewed and self.label_source is not None:
                raise ValueError("unreviewed natural items cannot have a label source")
        elif (self.source == "wikipedia" or self.article_title is not None or
              self.revision_id is not None or self.label_source is not None):
            raise ValueError("article provenance is only valid for natural items")

    @classmethod
    def from_dict(cls, row: dict[str, Any]) -> Item:
        expected = {"id", "category", "written", "target_span", "value", "accepted_spoken", "split", "source", "reviewed"}
        optional = {"article_title", "revision_id", "label_source"}
        missing = expected - row.keys()
        extra = row.keys() - expected - optional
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
            row = {key: value for key, value in asdict(item).items()
                   if value is not None or key not in {"article_title", "revision_id", "label_source"}}
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")
