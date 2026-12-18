"""The frozen V8 scorer. Torch is imported only by the GPU Worker."""
from hashlib import file_digest
import math
from pathlib import Path
from time import perf_counter

BASE_REVISION = "e61197ed45024b0ed8a2d74b80b4d909f1255473"
ADAPTER_SHA256 = "476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0"
ADAPTER_CONFIG_SHA256 = "b3f15d28cf95d56c0460ba02e6406a12767ed52fcde138e4159659ec54c58ca9"
BASE_FILES = {
    "REVISION": "084c3e7dd10f3bc6f9fc9f3d4b0973ffba1ad4ab0381bda2be5b9bdde91fdd4a",
    "chat_template.jinja": "6f682162495ec5b39fd9005c01b6aa2a74669379fe967039f1e2cbbe8752369d",
    "config.json": "d479c427a9ca5295218063d4f9aca4f297ab4ac27487cca7af42c84643d51ef0",
    "config_sentence_transformers.json": "6a153d6696f78fd588c1c728967f0b773ea869d3c6028f151ce71ebe49140762",
    "generation_config.json": "81051cd3f6e77013827148d0b8a6ead93f8ac390d5ab805f849199f0af6a08db",
    "merges.txt": "8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5",
    "model.safetensors": "27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b",
    "modules.json": "6f13b6b4a89e577b591b2077bca40c67c26541a6740a8809267cb474f90806a9",
    "sentence_bert_config.json": "3234ebd224d492cbe8d55d5ec80a3f408451c4db3005bafb64fe1c51c763e01e",
    "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
    "tokenizer_config.json": "253153d0738ceb4c668d2eff957714dd2bea0b56de772a9fdccd96cbf517e6a0",
    "vocab.json": "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910",
}
INSTRUCTION = "Given a web search query, retrieve relevant passages that answer the query"

# Exact prompt fragments from V7, commit 3c9b9f26 (retrieval_v7_models.py).
PREFIX = ("<|im_start|>system\nJudge whether the Document meets the requirements based on the Query "
          "and the Instruct provided. Note that the answer can only be \"yes\" or \"no\".<|im_end|>\n"
          "<|im_start|>user\n")
SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
MAX_LENGTH = 2048
MODEL_NAME = "Qwen3-Reranker-0.6B"
ADAPTER_VERSION = "pilot-v1"


def sha256_file(path):
    with Path(path).open("rb") as body:
        return file_digest(body, "sha256").hexdigest()


def verify_assets(base, adapter):
    for name, expected in BASE_FILES.items():
        if sha256_file(base/name) != expected:
            raise ValueError("base_manifest_mismatch")
    if (base/"REVISION").read_text().strip() != BASE_REVISION:
        raise ValueError("base_revision_mismatch")
    if sha256_file(adapter/"adapter_model.safetensors") != ADAPTER_SHA256:
        raise ValueError("adapter_manifest_mismatch")
    if sha256_file(adapter/"adapter_config.json") != ADAPTER_CONFIG_SHA256:
        raise ValueError("adapter_configuration_mismatch")


def order_scores(values):
    if not values or not all(math.isfinite(value) for value in values):
        raise ValueError("invalid_reranker_output")
    return sorted(range(len(values)), key=lambda i: (-values[i], i))


class InferenceCancelled(RuntimeError):
    pass


class QualityRanker:
    def __init__(self, base, adapter):
        verify_assets(base, adapter)
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if not torch.cuda.is_available():
            raise ValueError("cuda_unavailable")
        self.torch = torch
        self.device = "cuda"
        self.tokenizer = AutoTokenizer.from_pretrained(
            base, padding_side="left", local_files_only=True, trust_remote_code=False)
        model = AutoModelForCausalLM.from_pretrained(
            base, local_files_only=True, trust_remote_code=False,
            dtype=torch.float16, attn_implementation="sdpa", use_safetensors=True).to(self.device).eval()
        self.model = PeftModel.from_pretrained(model, adapter, is_trainable=False, local_files_only=True).eval()
        if self.model.training or any(p.requires_grad for p in self.model.parameters()):
            raise ValueError("adapter_not_frozen")
        self.prefix = self.tokenizer.encode(PREFIX, add_special_tokens=False)
        self.suffix = self.tokenizer.encode(SUFFIX, add_special_tokens=False)
        self.yes = self.tokenizer.convert_tokens_to_ids("yes")
        self.no = self.tokenizer.convert_tokens_to_ids("no")
        if self.yes == self.no:
            raise ValueError("scoring_token_collision")

    @property
    def identity(self):
        return {"model_name": MODEL_NAME, "base_revision": BASE_REVISION, "adapter_version": ADAPTER_VERSION,
                "adapter_sha256": ADAPTER_SHA256, "device": self.device, "dtype": "float16",
                "max_input_tokens": MAX_LENGTH, "batch_size": 1}

    def input_ids(self, query, passages):
        header = f"<Instruct>: {INSTRUCTION}\n<Query>: {query}\n<Document>: "
        room = MAX_LENGTH - len(self.prefix) - len(self.suffix)
        body = self.tokenizer([header + text for text in passages],
                              add_special_tokens=False, truncation=True, max_length=room,
                              return_attention_mask=False)["input_ids"]
        return [self.prefix + ids + self.suffix for ids in body]

    def score(self, query, passages, cancelled=lambda: False):
        """V8 yes_no_scores, with one candidate per forward and no KV cache."""
        if not 1 <= len(passages) <= 100:
            raise ValueError("candidate_count_invalid")
        torch = self.torch
        tick = perf_counter()
        ids = self.input_ids(query, passages)
        tokenization = (perf_counter() - tick)*1000
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        tick = perf_counter()
        base = self.model.get_base_model()
        scores = []
        with torch.inference_mode():
            for row in ids:
                if cancelled():
                    raise InferenceCancelled()
                batch = self.tokenizer.pad({"input_ids": [row]}, padding=True, return_tensors="pt").to(self.device)
                states = base.model(**batch, use_cache=False).last_hidden_state
                mask = batch["attention_mask"].long()
                last = (mask.cumsum(dim=-1)*mask).argmax(dim=-1)
                hidden = states[range(states.size(0)), last]
                logits = torch.nn.functional.linear(hidden, base.lm_head.weight[[self.no,self.yes]]).float()
                scores.append((logits[:,1]-logits[:,0]).item())
        torch.cuda.synchronize()
        order_scores(scores)
        return scores, {
            "max_input_tokens": max(map(len, ids)), "tokenize_ms": tokenization,
            "rerank_ms": (perf_counter()-tick)*1000,
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
            "steady_allocated_bytes": torch.cuda.memory_allocated(),
        }
