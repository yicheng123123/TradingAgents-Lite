"""Task-scoped S3 retrieval and C1 selection for the fixed-query RAG profile."""
from dataclasses import dataclass
from time import perf_counter

from .context_selection import _render_segments, _selection_segments
from .data import close_available
from .rag import Retriever, bm25, compact_json
from .verifier import verify_citations

QUERY = "Recent financial results, risks and company outlook"
PIT = ("historical_proxy", "verified_known_at")
EVIDENCE_BYTES = 3200


class ProductionS3(Retriever):
    def __init__(self, store, reranker, partition="development-v3"):
        super().__init__(store, reranker)
        self.partition = partition

    def search(self, query, task):
        tick = perf_counter()
        rows, filters = self._candidates(task.symbol, close_available(task.decision_date), self.partition, PIT, True)
        lexical = bm25(query, list(rows.values()), 50)
        dense = [(str(item.id), item.score) for item in self.store.search(query, filters, 50)] if rows else []
        pool = list(dict.fromkeys(key for key, _ in [*lexical, *dense]))
        if not set(pool) <= rows.keys():
            raise ValueError("Retriever candidate outside eligible task scope")
        scores, resources = self.reranker.score(query, [rows[key]["text"] for key in pool])
        order = sorted(zip(pool, scores, strict=True), key=lambda item: (-item[1], item[0]))
        return [rows[key] for key, _ in order[:5]], {
            "eligible": len(rows), "bm25": len(lexical), "dense": len(dense), "pool": len(pool),
            "reranker_ms": resources["milliseconds"], "latency_ms": (perf_counter()-tick)*1000,
            "peak_reranker_gpu_bytes": resources["peak_allocated_bytes"],
        }


def select_evidence(rows, task, query, limit, *, partition):
    output = []
    seen = set()
    for row in rows[:limit]:
        key = "chunk:" + row["chunk_id"]
        if key in seen:
            continue
        seen.add(key)
        fields = ("source_type","eligible_at","pit_level","document_id","page","start","end",
                  "source_url","version_id","raw_hash","ticker","dataset_partition")
        item = {field:row[field] for field in fields}
        for field in ("source_company_name", "source_ticker", "source_dataset_partition", "source_version_id"):
            if field in row:
                item[field] = row[field]
        item["evidence_id"] = key
        if not verify_citations([key], {key:item}, {key}, task, partition=partition)["passed"]:
            raise ValueError("Unverified RAG evidence version or timing")
        options = _selection_segments(f"{task.symbol} financial results risk outlook", query, row["text"])
        to_try = [_render_segments(row["text"], option["segments"]) for option in options]
        for text,segments in to_try:
            trial = {**item,"excerpt":text}
            if segments is not None:
                trial["token_spans"] = segments
            wire = {"status":"available","items":[*output,trial]}
            if len(compact_json(wire).encode()) <= EVIDENCE_BYTES:
                output.append(trial)
                break
    return output


@dataclass(frozen=True)
class DecisionRag:
    searcher: ProductionS3
    task: object
    partition: str
    config = type("FixedRagConfig", (), {"dispatch": "fixed"})()

    def search(self, query, limit=None):
        if query != QUERY:
            raise ValueError("S3 financial decisions use the frozen fixed query")
        rows, audit = self.searcher.search(query, self.task)
        items = select_evidence(rows, self.task, query, min(limit or 5, 5), partition=self.partition)
        return {"status": "available" if items else "unavailable", "items": items,
                "retrieval_trace": {**audit, "mode": "S3", "context": "C1-segments",
                                    "selected_count": len(items),
                                    "selected_ids": [item["evidence_id"] for item in items]}}
