import pytest


def test_ctc_inventory_mask_preserves_blank_and_suppresses_other_phones():
    torch = pytest.importorskip("torch")
    from sfbench.phoneme.recognizer import mask_ctc_logits

    class Tokenizer:
        pad_token_id = 0

        @staticmethod
        def get_vocab():
            return {"<pad>": 0, "ə": 1, "k": 2, "|": 3}

    logits = torch.tensor([[[0.0, 1.0, 9.0, -1.0]]])
    masked = mask_ctc_logits(logits, Tokenizer(), {"ə"})
    assert masked.argmax(dim=-1).item() == 1
    assert torch.isneginf(masked[..., 2]).all()
    assert masked[..., 0].item() == 0.0
