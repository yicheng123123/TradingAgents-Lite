"""Regression checks for the offline V8 scoring and discovery helpers."""
from types import SimpleNamespace

import pytest

from tradingagents_lite.retrieval_v8 import LOCATOR, baseline, write
from tradingagents_lite.retrieval_v8_lora import input_ids, last_effective_hidden, query_pairwise_loss
from tradingagents_lite.retrieval_v8_pdf_probe import normalized


def test_frozen_baseline_values_and_denominators():
    result = baseline()
    assert result["calibration_count"] == 49
    assert result["public_count"] == 99
    assert result["measurements"]["V7_public_recall_at_5"] == pytest.approx(.6801346801)


def test_locator_and_normalization_preserve_financial_signs():
    locator = LOCATOR.fullmatch("ADI/2009/page_49.pdf")
    assert locator.groups() == ("ADI", "2009", "49")
    assert not LOCATOR.fullmatch("ADI/2009/../page_49.pdf")
    assert normalized(" 2024  −1,034.27  (82.00)") == "2024-1034.27(82.00)"


def test_same_inputs_are_reusable_but_cannot_replace_frozen_data(tmp_path):
    path = tmp_path / "manifest.json"
    write(path, {"value": 1})
    write(path, {"value": 1})
    with pytest.raises(FileExistsError):
        write(path, {"value": 2})


def test_qwen_inputs_reserve_prefix_and_suffix_inside_cap():
    def tokenize(rows, **kwargs):
        assert kwargs["max_length"] == 2045
        assert kwargs["add_special_tokens"] is False
        assert kwargs["truncation"] is True
        assert rows[0].startswith("<Instruct>: Given a web search query")
        assert rows[0].endswith("\n<Query>: sample\n<Document>: passage")
        return {"input_ids": [[5] * kwargs["max_length"]]}

    ranker = SimpleNamespace(prefix=[1, 2], suffix=[3], tokenizer=tokenize)
    row, = input_ids(ranker, "sample", ["passage"])
    assert len(row) == 2048
    assert row[:3] == [1, 2, 5] and row[-1] == 3



def test_add_adapter_rebinds_ranker_scoring_model(monkeypatch):
    import sys
    import types

    from tradingagents_lite.retrieval_v8_lora import add_adapter

    class Param:
        requires_grad = True

    class Wrapped:
        def __init__(self, base):
            self.base = base

        def named_parameters(self):
            return [("model.layers.0.q_proj.lora_A.default.weight", Param())]

    def get_peft_model(base, config):
        return Wrapped(base)

    monkeypatch.setitem(sys.modules, "peft", types.SimpleNamespace(
        LoraConfig=lambda **kwargs: kwargs,
        TaskType=types.SimpleNamespace(CAUSAL_LM="causal"),
        get_peft_model=get_peft_model,
    ))
    base = object()
    ranker = SimpleNamespace(model=base)
    adapter = add_adapter(ranker, gradient_checkpointing=False)
    assert adapter is ranker.model
    assert adapter.base is base

def test_last_effective_token_and_gradient_with_padding():
    torch = pytest.importorskip("torch")
    states = torch.arange(8, dtype=torch.float32).reshape(2, 4, 1).requires_grad_()
    last = last_effective_hidden(states, torch.tensor([[0, 0, 1, 1], [1, 1, 0, 0]]))
    assert last.flatten().tolist() == [3., 5.]
    last.sum().backward()
    assert states.grad.flatten().tolist() == [0., 0., 0., 1., 0., 1., 0., 0.]


def test_pairwise_loss_averages_each_query_and_preserves_gradient():
    torch = pytest.importorskip("torch")
    positive = torch.tensor([1., 2.], requires_grad=True)
    negative = torch.tensor([0., -1., -2.], requires_grad=True)
    loss = query_pairwise_loss(positive, negative)
    expected = sum(torch.nn.functional.softplus(n - p).item()
                   for p in positive for n in negative) / 6
    assert loss.item() == pytest.approx(expected)
    assert query_pairwise_loss(positive, negative.repeat(2)).item() == pytest.approx(expected)
    loss.backward()
    assert (positive.grad < 0).all()
    assert (negative.grad > 0).all()
    with pytest.raises(ValueError):
        query_pairwise_loss(positive, torch.empty(0))
