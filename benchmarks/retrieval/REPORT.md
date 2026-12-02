# Public FinanceBench Retrieval

## V1–V7 public re-evaluation

The highest recorded result is **68.01% Page Recall@5** from A1-V7, on the same 99-question public FinanceBench retrieval set used in previous re-evaluations.

| Version | Page Recall@5 | Status |
|---|---:|---|
| V1 / R3 | 39.90% | Baseline |
| V2 | 41.92% | Weighted fusion and diversity study |
| V3 / S3 | 53.54% | H2 retrieval remains based on this configuration |
| V4 / E3 | 55.05% | Embedding comparison |
| V6 | 59.09% | Historical research result |
| V7 | **68.01%** | Unfine-tuned page-ranking research configuration |

V7 improved by **28.11 percentage points** over R3 and **8.92 points** over V6. Its company-cluster paired 95% interval against V6 is **[−2.06, +19.33] points**, which includes zero; 18 questions improved, 10 regressed and 71 tied. Recall@1/3/10 were 32.83% / 62.12% / 77.61%. Document Recall@5 was 95.96%.

The V7 pipeline combines Chunk, Page and Table retrieval, P4 hybrid candidate fusion, the top 100 candidate pages, a joint Page + Chunk view, and **Qwen3-Reranker-0.6B** with a 2048-token input cap. It returns at most five source-traceable original chunks. The frozen arm is `qwen-2048-generic`, FP16, joint view. This is a quality-first research configuration; mean / P95 end-to-end latency was **22.27 / 31.63 seconds**. It does not replace the v1.0 H1 or H2 runtime configurations.

### Candidate and ranking limits

On the public set, Candidate Oracle@5 rose from **87.04% in V6** to **93.43% in V7**, while the V7 reranker achieved 68.01%. The **25.42-point in-pool ranking gap** and **6.57-point candidate coverage gap** are separate error sources. Candidate Oracle uses labels to compute a theoretical ceiling and is not a deployable retrieval algorithm.

## Calibration — separate from public re-evaluation

The 49-question Calibration split reached 80.61% Page Recall@5 and 97.62% Candidate Oracle@5. Company-held-out ranking-selection stability was 79.59% conditional on the globally selected candidate pool and input view. **80.61% is not the public Test score.** The V7 result did not meet its 80% public research goal. The public set has been reused in prior experiments, so this is historical public re-evaluation, not independent generalization validation.

## Earlier V5/V5.1 context-delivery studies

V5 and V5.1 used S3 candidates to study context delivery and financial-row preservation; their results are not additional ranking versions and are not included as Recall@5 values above. The V1–V6 original reports and V7 freeze remain available through the [experiment index](../../docs/experiment-index.md) and fixed V7 archive commit.

## V7 archive and reproduction

- [Frozen V7 commit](https://github.com/yicheng123123/TradingAgents-Lite/commit/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c)
- [Original full report](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/REPORT.md)
- [Frozen configuration](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/freeze.json)
- [Reranker comparisons](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/reranker-comparison.json)
- [Candidate coverage](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/candidate-coverage.json)
- [Reproduction commands](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/COMMANDS.md)

The full source, freeze, test record and local experiment artifacts are retained at the fixed V7 commit. No real GLM request or GLM token was used. Private Test and V3 Holdout were not accessed. No reranker training or independent generalization evaluation has been completed.
