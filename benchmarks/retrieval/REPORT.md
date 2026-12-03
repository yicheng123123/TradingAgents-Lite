# Public FinanceBench Retrieval

## V1–V8 public re-evaluation

The final retrieval research result is **75.93% Page Recall@5** from the financial LoRA reranker, on the same 99-question public FinanceBench set used in earlier re-evaluations.

| Version | Page Recall@5 | Status |
|---|---:|---|
| V1 / R3 | 39.90% | Baseline |
| V2 | 41.92% | Weighted fusion and diversity study |
| V3 / S3 | 53.54% | H2 retrieval remains based on this configuration |
| V4 / E3 | 55.05% | Embedding comparison |
| V6 | 59.09% | Historical research result |
| V7 | 68.01% | Multi-granularity page ranking |
| V8 | **75.93%** | Financial hard-negative LoRA on the frozen V7 candidate pool |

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

The full source, freeze, test record and local experiment artifacts are retained at the fixed V7 commit. No real GLM request or GLM token was used. Private Test and V3 Holdout were not accessed. V7 used its original untuned reranker. The independent generalization evaluation remains unrun.

## V8 financial LoRA

The finished Pilot used 200 train queries and 600 pairs, one epoch and 50 optimizer steps. LoRA trained 4,587,520 of 600,364,032 parameters (0.7641%). The GPU step log totals 763.73 seconds on an RTX 4060 Laptop GPU with peak allocated/reserved memory of 2.64/2.89 GB.

Each pair uses a support page verified against its source filing and a high-ranked non-support page. Screening excludes alternate support, partial support and unreliable text. The loss averages softplus(score_negative − score_positive) within each query and then across queries.

| Page ranking metric | Base | Financial LoRA |
|---|---:|---:|
| Recall@1 | 32.83% | 43.94% |
| Recall@3 | 62.12% | 68.35% |
| Recall@5 | 68.01% | 75.93% |
| Recall@10 | 77.61% | 86.53% |
| MRR@10 | 0.5246 | 0.6329 |
| Candidate Oracle@5 | 93.43% | 93.43% |

The displayed Recall@5 values differ by 7.92 percentage points. The unrounded mean paired difference rounds to 7.91 points, with a company-clustered 95% CI of [+1.08, +16.19] points. Across 99 questions, 15 improved, 7 declined and 77 tied. The improvement over V1/R3 is 36.03 points. V8 model forward latency is 13.52 s mean and 16.20 s P95, excluding tokenization, retrieval and input assembly.

The 50-question Pilot Development split went from 49.00% to 79.91% support-page Recall@5 and informed checkpoint acceptance. The final public replay used frozen candidates and a single frozen prediction run. The planned independent test and larger training run were closed at Pilot scale. V8 remains a research configuration.

[Final report](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/REPORT.md) · [Independent scores](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/public-replay-results.json) · [Freeze](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/freeze.json) · [Reproduction](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/COMMANDS.md)
