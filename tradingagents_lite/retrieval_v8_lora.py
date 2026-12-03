"""Differentiable Qwen score and pairwise objective for the V8 experiment."""
from __future__ import annotations

import argparse
from importlib.metadata import version
import math
from pathlib import Path

from .retrieval_v7_models import GENERIC, Qwen
from .retrieval_v8 import OUT, V7_ARCHIVE, V7_DIR, digest, read, write

MAX_LENGTH = 2048
TARGET_MODULES = ("q_proj", "k_proj", "v_proj", "o_proj")
RANK = 16
ALPHA = 32
DROPOUT = 0.05


def input_ids(ranker, query, passages):
    header = f"<Instruct>: {GENERIC}\n<Query>: {query}\n<Document>: "
    room = MAX_LENGTH - len(ranker.prefix) - len(ranker.suffix)
    body = ranker.tokenizer([header + text for text in passages],
                            add_special_tokens=False, truncation=True, max_length=room,
                            return_attention_mask=False)["input_ids"]
    return [ranker.prefix + ids + ranker.suffix for ids in body]


def last_effective_hidden(hidden, attention_mask):
    """Gather the last token selected by each mask, including left padding."""
    mask = attention_mask.long()
    last = (mask.cumsum(dim=-1) * mask).argmax(dim=-1)
    return hidden[range(hidden.size(0)), last]


def yes_no_scores(ranker, ids):
    torch = ranker.torch
    # PEFT wraps AutoModelForCausalLM; resolve the wrapped base model so both
    # the transformer forward pass and the yes/no head include active LoRA weights.
    lm_model = ranker.model.get_base_model() if hasattr(ranker.model, "get_base_model") else ranker.model
    device = lm_model.lm_head.weight.device
    batch = ranker.tokenizer.pad({"input_ids": ids}, padding=True, return_tensors="pt").to(device)
    states = lm_model.model(**batch, use_cache=False).last_hidden_state
    hidden = last_effective_hidden(states, batch["attention_mask"])
    weight = lm_model.lm_head.weight[[ranker.no, ranker.yes]]
    logits = torch.nn.functional.linear(hidden, weight).float()
    return logits[:, 1] - logits[:, 0]


def query_pairwise_loss(positive, negative):
    """Mean softplus over positive/negative pairs for one query."""
    from torch.nn.functional import softplus

    if positive.ndim != 1 or negative.ndim != 1 or positive.numel() == 0 or negative.numel() == 0:
        raise ValueError("Expected nonempty vectors of positive and negative scores")
    return softplus(negative[None, :] - positive[:, None]).mean()


def add_adapter(ranker, *, gradient_checkpointing=True):
    from peft import LoraConfig, TaskType, get_peft_model

    adapter = get_peft_model(ranker.model, LoraConfig(
        r=RANK, lora_alpha=ALPHA, lora_dropout=DROPOUT, target_modules=list(TARGET_MODULES),
        bias="none", task_type=TaskType.CAUSAL_LM))
    trainable = [(name, param) for name, param in adapter.named_parameters() if param.requires_grad]
    if not trainable or any(".lora_" not in name for name, _ in trainable):
        raise ValueError("Only LoRA parameters may be trainable")
    # Every scorer reads ranker.model. Rebind it so inference and training operate
    # through the exact same PEFT-wrapped module, rather than silently scoring Base.
    ranker.model = adapter
    if gradient_checkpointing:
        ranker.model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    return adapter


def load_verified_base(directory):
    freeze = read(V7_ARCHIVE / "freeze.json")
    expected = freeze["hashes"]["weights"]["Qwen-Reranker"]
    for filename, fingerprint in expected.items():
        if digest(directory / filename) != fingerprint:
            raise ValueError(f"V7 model asset changed: {filename}")
    return Qwen(directory, rerank=True)


def inspect_runtime(directory: Path):
    """Load the exact base and check zero-step parity using synthetic strings."""
    ranker = load_verified_base(directory)
    torch = ranker.torch
    free_before, total = torch.cuda.mem_get_info()
    torch.cuda.reset_peak_memory_stats()
    query = "Which passage contains the placeholder?"
    passages = ["A placeholder token.", "Unrelated placeholder sequence. " * 1100]
    ids = input_ids(ranker, query, passages)
    with torch.inference_mode():
        expected, _ = ranker.score_lengths(query, passages, (MAX_LENGTH,), GENERIC)
        base = yes_no_scores(ranker, ids)
        base_vs_v7 = (base.sigmoid() - torch.tensor(expected[MAX_LENGTH][0], device=base.device)).abs().max().item()
    torch.cuda.reset_peak_memory_stats()
    adapter = add_adapter(ranker)
    adapter.eval()
    with torch.inference_mode():
        zero_step = yes_no_scores(ranker, ids)
    delta = (base - zero_step).abs().max().item()
    if not math.isfinite(delta) or delta > 1e-4 or base_vs_v7 > 1e-4:
        raise ValueError("Zero-step adapter or padded scoring disagrees with base")
    trainable, params = adapter.get_nb_trainable_parameters()
    return {
        "status": "zero_step_check_passed", "data": "synthetic_strings_for_inference_only",
        "versions": {name: version(name) for name in ("torch", "transformers", "peft", "accelerate")},
        "cuda": torch.version.cuda, "bf16_supported": torch.cuda.is_bf16_supported(),
        "gpu": torch.cuda.get_device_name(), "total_gpu_bytes": total,
        "free_gpu_after_base_load_bytes": free_before,
        "adapter_probe_peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "adapter_probe_peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "sequence_lengths": [len(item) for item in ids], "model_revision": ranker.metadata["revision"],
        "base_weight_sha256": digest(directory / "model.safetensors"),
        "trainable_parameters": trainable, "total_parameters": params,
        "trainable_percent": trainable / params * 100,
        "direct_v7_probability_max_abs_difference": base_vs_v7,
        "initialized_adapter_logit_margin_max_abs_difference": delta,
        "training_steps": 0, "optimizer_state_bytes": None, "training_peak_gpu_bytes": None,
        "glm_requests": 0, "glm_tokens": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("inspect",))
    parser.add_argument("--model", type=Path,
                        default=V7_DIR / "data/a1-v7/models/Qwen3-Reranker-0.6B")
    parser.add_argument("--out", type=Path, default=OUT / "resource-profile.json")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Resource measurement already exists: {args.out}")
    write(args.out, inspect_runtime(args.model))


if __name__ == "__main__":
    main()
