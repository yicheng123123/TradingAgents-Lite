"""Quality V8 frozen P4 retrieval and LoRA reranking for the application."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
import sys
from threading import RLock
from time import perf_counter

from .data import close_available
from .decision_retrieval import select_evidence
from .quality_v8_assets import QualityV8Assets, QualityV8ConfigurationError
from .retrieval_v7_index import Catalog
from .retrieval_v7_rank import paired_text, packet, page_rank, select_pages

ACTIVE_MODELS = ("small", "m3", "qwen")
MAX_LENGTH = 2048
INSTRUCTION = "Given a web search query, retrieve relevant passages that answer the query"


class QualityV8Search:
    def __init__(self, assets: QualityV8Assets):
        self.assets = assets
        self._catalog_instance = None
        self._reranker = None
        self._lock = RLock()

    @classmethod
    def from_environment(cls):
        return cls(QualityV8Assets.from_environment())

    def _catalog(self, cutoff):
        if self._catalog_instance is None:
            self._catalog_instance = Catalog(self.assets.page_index_dir, ACTIVE_MODELS,
                                    asset_paths=self.assets.catalog_paths(),
                                    partition=self.assets.source_partition)
        self._catalog_instance.set_cutoff(cutoff)
        return self._catalog_instance

    def _model(self):
        if self._reranker is not None:
            return self._reranker
        import torch
        if not torch.cuda.is_available():
            raise QualityV8ConfigurationError("Quality V8 requires CUDA; CPU fallback is disabled.")
        if self.assets.peft_runtime is not None:
            sys.path.insert(0, str(self.assets.peft_runtime))
        try:
            from peft import PeftModel
            from .retrieval_v7_models import Qwen
            ranker = Qwen(self.assets.model_home / "Qwen3-Reranker-0.6B", rerank=True)
            ranker.model = PeftModel.from_pretrained(
                ranker.model, self.assets.adapter_dir, is_trainable=False)
            ranker.model.eval()
            if ranker.model.training or any(p.requires_grad for p in ranker.model.parameters()):
                raise QualityV8ConfigurationError("V8 adapter was not loaded frozen in eval mode.")
            if ranker.metadata.get("revision") != "e61197ed45024b0ed8a2d74b80b4d909f1255473":
                raise QualityV8ConfigurationError("Loaded V8 base revision differs from its freeze.")
            self._reranker = ranker
            return ranker
        except QualityV8ConfigurationError:
            raise
        except Exception as exc:
            raise QualityV8ConfigurationError(
                f"Quality V8 reranker could not load ({type(exc).__name__}); no fallback was attempted."
            ) from exc

    @staticmethod
    def _input_ids(ranker, query, passages):
        room = MAX_LENGTH - len(ranker.prefix) - len(ranker.suffix)
        header = f"<Instruct>: {INSTRUCTION}\n<Query>: {query}\n<Document>: "
        body = ranker.tokenizer([header + text for text in passages],
                                add_special_tokens=False, truncation=True, max_length=room,
                                return_attention_mask=False)["input_ids"]
        return [ranker.prefix + ids + ranker.suffix for ids in body]

    @staticmethod
    def _scores(ranker, sequences):
        torch = ranker.torch
        base = ranker.model.get_base_model()
        weights = base.lm_head.weight[[ranker.no, ranker.yes]]
        scores = []
        for sequence in sequences:
            batch = ranker.tokenizer.pad({"input_ids": [sequence]}, padding=True,
                                         return_tensors="pt").to("cuda")
            with torch.inference_mode():
                states = base.model(**batch, use_cache=False).last_hidden_state
                mask = batch["attention_mask"].long()
                last = (mask.cumsum(dim=-1) * mask).argmax(dim=-1)
                hidden = states[range(states.size(0)), last]
                logits = torch.nn.functional.linear(hidden, weights).float()
            scores.append(float((logits[:, 1] - logits[:, 0]).item()))
        torch.cuda.synchronize()
        return scores

    @staticmethod
    def _task_projection(source, symbol, partition):
        row = dict(source)
        row["source_company_name"] = row.get("ticker")
        row["source_ticker"] = row.get("ticker")
        row["source_dataset_partition"] = row.get("dataset_partition")
        row["source_version_id"] = row.get("version_id")
        row["ticker"], row["dataset_partition"] = symbol, partition
        eligible = datetime.fromisoformat(row["eligible_at"])
        fields = [row.get("dataset_partition"), row.get("ticker"), row.get("source_type"),
                  row.get("document_id"), row.get("raw_hash"), eligible.timestamp()]
        row["version_id"] = hashlib.sha256(
            json.dumps(fields, ensure_ascii=False).encode("utf-8")).hexdigest()
        return row

    def search(self, query, task, *, partition="development"):
        if not isinstance(query, str) or not query.strip() or len(query.encode("utf-8")) > 2048:
            raise ValueError("Quality V8 query must contain 1-2048 UTF-8 bytes.")
        symbol = task.symbol.upper()
        company = self.assets.company_aliases.get(symbol)
        if company is None:
            raise QualityV8ConfigurationError(
                f"Quality V8 corpus does not include {symbol}; no S3 fallback was attempted.")
        cutoff = close_available(task.decision_date)
        q = {"id": task.task_id, "company": company, "query": query,
             "cutoff": cutoff, "source_partition": self.assets.source_partition}
        with self._lock:
            catalog = self._catalog(cutoff)
            raw, timing = catalog.candidates(q, ACTIVE_MODELS, cutoff=cutoff)
            selected = select_pages(raw, catalog, "P4-hybrid", 100)
            if not selected or not selected["pages"]:
                raise QualityV8ConfigurationError(
                    f"No {company} page is eligible at task cutoff {cutoff.isoformat()}.")
            candidates, assemble_ms = packet(q, catalog, raw, selected)
            for name in (*ACTIVE_MODELS, "small-legacy"):
                catalog.close_model(name)
            ranker = self._model()
            texts = [paired_text(row, catalog, "joint") for row in candidates]
            ids = self._input_ids(ranker, query, texts)
            start = perf_counter()
            scores = self._scores(ranker, ids)
            rerank_ms = (perf_counter() - start) * 1000
            ranked = page_rank(candidates, scores)
            pool = {key for row in candidates for key in row["chunks"]}
            if len(ranked) != len(candidates) or len(set(ranked)) != len(ranked) or not set(ranked) <= pool:
                raise RuntimeError("V8 ranking escaped or duplicated its frozen page pool.")
            rows = [self._task_projection(catalog.rows[key], symbol, partition)
                    for key in ranked[:5]]
            return rows, {
                "mode": "quality_v8", "candidate_pool": "P4-hybrid/100",
                "candidate_pages": len(candidates), "returned_pages": len(rows),
                "retrieval_ms": sum(row["ms"] for row in timing.values()),
                "assembly_ms": assemble_ms, "reranker_ms": rerank_ms,
                "reranker_model": "Qwen3-Reranker-0.6B+Pilot-LoRA",
                "max_input_tokens": max(map(len, ids)), "return_k": 5,
            }


class QualityV8Rag:
    config = type("QualityV8Config", (), {"dispatch": "fixed"})()

    def __init__(self, searcher: QualityV8Search, task, partition):
        self.searcher, self.task, self.partition = searcher, task, partition

    @property
    def default_query(self):
        return (f"{self.task.symbol} {self.task.decision_date.year} annual financial results "
                "revenue earnings cash flow outlook and material risks")

    def search(self, query, limit=None):
        rows, trace = self.searcher.search(query, self.task, partition=self.partition)
        items = select_evidence(rows, self.task, query, min(limit or 5, 5),
                                partition=self.partition)
        return {
            "status": "available" if items else "unavailable",
            "items": items,
            "retrieval_trace": {**trace, "context": "C1-segments",
                                "selected_count": len(items),
                                "selected_ids": [item["evidence_id"] for item in items]},
        }
