import pytest

from sfbench.items.schema import Item


def test_reviewed_natural_items_require_adjudication_source():
    fields = {
        "id": "natural-numbers-0001",
        "category": "numbers",
        "written": "There were 42 samples in the report.",
        "target_span": "42",
        "value": "42",
        "accepted_spoken": ["forty-two"],
        "split": "natural",
        "source": "wikipedia",
        "reviewed": True,
        "article_title": "Example",
        "revision_id": "123456",
    }
    with pytest.raises(ValueError, match="label source"):
        Item.from_dict(fields)
    fields["label_source"] = "unanimous"
    assert Item.from_dict(fields).label_source == "unanimous"
    fields["label_source"] = "adjudicated"
    assert Item.from_dict(fields).label_source == "adjudicated"


def test_unreviewed_natural_items_cannot_claim_a_label_source():
    with pytest.raises(ValueError, match="cannot have a label source"):
        Item(
            id="natural-numbers-0001", category="numbers",
            written="There were 42 samples in the report.", target_span="42", value="42",
            accepted_spoken=["forty-two"], split="natural", source="wikipedia", reviewed=False,
            article_title="Example", revision_id="123456", label_source="unanimous",
        )
