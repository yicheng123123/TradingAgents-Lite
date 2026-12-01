# V7 Calibration and public replay protocol

## Scope and selection

- Calibration is the original 49 questions across 11 companies. Historical published Test remains 99 questions. No independent test labels or Private Test content enter this experiment.
- Keep original FinanceBench page Recall@5: macro-average on the original question denominator. A repeated page scores at most once and all five slots normally correspond to original fragments or exact PDF source slices.
- Candidate pool sweep uses 50, 100, 150 and 300 units per channel, then a page cap of the same size after deduplication and rank fusion. The smallest hybrid pool with Calibration Candidate Oracle@5 at least 95% wins. Break ties by Oracle and retrieval time. If none pass, prioritize Oracle then candidate page recall. Repeat candidate choice with one company left out as a stability check.
- Compare ranking arms on that same fixed page pool. Selection compares Recall@5, Recall@1, MRR@10, strict line coverage, then candidate count. Compare model lengths and instructions using the better of the page/joint BGE inputs, chosen solely on Calibration. The ranking company-held-out analysis is conditional on the common candidate pool and representation chosen using all 49 questions.
- Freeze weights, indexes, code, query scope and the selected arm. Do one public rank pass, save the tracked IDs and original source spans in the local prediction archive, then read the public scoring evidence. Resume skips completed files and uses the same frozen configuration. Historical public metrics are read from their archives.

## Fixed-pool rankings

- R0: reuse V6's weighted financial ranker and distinct-page policy on the V7 pool. The exact historical V6 candidate pool/ranking is separately replayed as Phase 0. Fixed-pool R0 does not import V6 per-query rank or labels.
- R1: score the two best original source chunks within a page, and aggregate with max or top-two mean. A page with one legal chunk uses that chunk's score. Return the most relevant chunk on each page.
- R2: score the full PDF page, then pick the retrieval-ranked original fragment for the page.
- R3: score the strongest original chunk, optional original layout excerpt, and full page as one serialized passage.
- R4: compare the same page ordering as R2 and select the within-page chunk by its reranker score. Page recall should match R2; row coverage may differ.
- R5: a small competition between page relevance and additional metric/period coverage for questions that request multiple facets. It only changes the leading 15-page order and keeps five output slots.
- BGE cross-encoder and Qwen 0.6B compare identical legal page pools and the selected representation at 512/1024/2048/4096 tokens. The Qwen generic and financial instructions use the same prompt format and two-token head scoring. The financial instruction exposes only general relevance criteria. No model receives expected answers, document allowlists derived from evidence, or labeled pages.

This protocol is for quality research. Direct model timing, shared-batch estimator timing and end-to-end latency must be distinguished. Row and table diagnostics are heuristic source checks. They do not replace human gold labeling.

The all-length Qwen comparison may reuse causal prefill states across caps. Adoption requires agreement of the official two-token scorer on the independent inference smoke and unchanged Top-5 membership on that smoke. Pre-existing direct comparison checkpoints are kept in a separate local directory; the full 49-question Qwen grid is then evaluated with one engine. The equivalence smoke passed. On four real Calibration cases, 27 of 32 comparisons shared Top-5 membership, and 23 matched exact order. Small FP16 differences therefore matter at ranking cutoffs. The optimized engine is a fixed benchmark implementation rather than a rank-identical replacement. Both full Calibration and the single frozen public replay use the same batching and max-4096 causal prefill. Public scores only the frozen cap's suffix. Shared-prefill estimates are labeled separately from standalone, full-prefill device timings.
