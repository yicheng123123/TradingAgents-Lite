# Experiment index

These references pin the original source, report, adjacent dependencies and freeze files. Check out the cited SHA in a separate worktree to reproduce a frozen experiment. Local data, model weights and ledger prerequisites still apply. Commands in historical archives may be paid or require explicit authorization. The release Quick Start is offline.

## A1 V1

FinanceBench public page-anchor retrieval; BM25, Dense, RRF and reranking. R3 baseline Recall@5 39.90%.
Original baseline, not the H2 S3 configuration.

`main` · [16d151b17be0](https://github.com/yicheng123123/TradingAgents-Lite/commit/16d151b17be0835e1b31c4dbf639afec5ce7c955) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/16d151b17be0835e1b31c4dbf639afec5ce7c955/results/a1-rag-local-001/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/16d151b17be0835e1b31c4dbf639afec5ce7c955/tradingagents_lite/rag_benchmark.py)

## A1 V2

FinanceBench 49 calibration / 99 public Test; weighted RRF and page diversity vs E0. Test 41.92%; paired CI includes zero.
Not adopted as final H2 ranking.

`experiment/a1-retrieval-v2` · [7249c9eb3e0b](https://github.com/yicheng123123/TradingAgents-Lite/commit/7249c9eb3e0b8cbc7eb57a1f69a289613a7f8662) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/7249c9eb3e0b8cbc7eb57a1f69a289613a7f8662/results/a1-retrieval-v2/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/7249c9eb3e0b8cbc7eb57a1f69a289613a7f8662/results/a1-retrieval-v2/REPORT.md)

## A1 V3

FinanceBench public page proxy; S3 full candidate rerank vs RRF/depth variants. Test Recall@5 53.54%; hot mean about 2.52× E0.
S3 became the financial-decision H2 retriever.

`experiment/a1-retrieval-v3` · [ee7998438ffe](https://github.com/yicheng123123/TradingAgents-Lite/commit/ee7998438ffeee4d786eed46dcb925d1798afaf9) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/ee7998438ffeee4d786eed46dcb925d1798afaf9/results/a1-retrieval-v3/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/ee7998438ffeee4d786eed46dcb925d1798afaf9/results/a1-retrieval-v3/REPORT.md)

## A1 V4

FinanceBench 99; BGE-M3 vs BGE-small. E3-m3 Recall@5 55.05%; paired CI includes zero.
BGE-small remains in H2.

`experiment/a1-retrieval-v4-embedding` · [8b561a9d28b2](https://github.com/yicheng123123/TradingAgents-Lite/commit/8b561a9d28b23aba73f2ecb900b1e757f89c8027) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/8b561a9d28b23aba73f2ecb900b1e757f89c8027/results/a1-retrieval-v4/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/8b561a9d28b23aba73f2ecb900b1e757f89c8027/results/a1-retrieval-v4/REPORT.md)

## A1 V5

FinanceBench frozen S3 candidates; C1 vs C2–C4 compression. C4 saved context but lost evidence and numeric coverage.
Retained C1.

`experiment/a1-v5-context-compression` · [9e659536eba6](https://github.com/yicheng123123/TradingAgents-Lite/commit/9e659536eba66baa97f3ff868ed678160f79a7bd) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/9e659536eba66baa97f3ff868ed678160f79a7bd/results/a1-v5-context-compression/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/9e659536eba66baa97f3ff868ed678160f79a7bd/results/a1-v5-context-compression/COMMANDS.md)

## A1 V5.1

FinanceBench 49 calibration; D0/D1 and corrected C2–C4 diagnostics. D1 delivered the same context as C1; no candidate met the gate.
Retained C1.

`experiment/a1-v5.1-compression-diagnosis` · [6d9e99f042e4](https://github.com/yicheng123123/TradingAgents-Lite/commit/6d9e99f042e456b6bd5be0482c0a4a9b8db6dcdc) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/6d9e99f042e456b6bd5be0482c0a4a9b8db6dcdc/results/a1-v5.1-compression-diagnosis/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/6d9e99f042e456b6bd5be0482c0a4a9b8db6dcdc/results/a1-v5.1-compression-diagnosis/COMMANDS.md)

## A1 V6

FinanceBench 99 public Test; Q4/F5 vs E0, S3 and E3. Test Recall@5 59.09%, below the 70% target.
Historical V6 result; not adopted in H2.

`experiment/a1-v6-financial-retrieval` · [1b2eab0486e8](https://github.com/yicheng123123/TradingAgents-Lite/commit/1b2eab0486e8faa114779f4e06febf04e832e8f0) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/1b2eab0486e8faa114779f4e06febf04e832e8f0/results/a1-v6-financial-retrieval/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/1b2eab0486e8faa114779f4e06febf04e832e8f0/results/a1-v6-financial-retrieval/COMMANDS.md)

## A1 V7

FinanceBench public retrieval re-evaluation, 99 questions. Multi-granularity Chunk/Page/Table candidate fusion with Qwen3-Reranker-0.6B reached 68.01% Page Recall@5 and 93.43% Candidate Oracle@5. Calibration was 80.61%; the paired company-cluster CI against V6 includes zero. This is an archived, quality-first research configuration, not the v1.0 H2 runtime default. The public dataset has prior reuse; independent generalization validation is not complete.

`archive/a1-v7-page-ranking` · [Frozen commit 3c9b9f26db28](https://github.com/yicheng123123/TradingAgents-Lite/commit/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c) · [Curated report](../benchmarks/retrieval/REPORT.md) · [Original V7 report](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/REPORT.md) · [Reproduction commands](https://github.com/yicheng123123/TradingAgents-Lite/blob/3c9b9f26db28a92e35a6e2ac7bcaf92e99caf64c/results/a1-v7-page-ranking/COMMANDS.md)

## A2 V1

20 Development offline replay; M1/M2/M3. M3 reduced context from 29,620 to 18,534 bytes and kept 48/48 delivered references.
Optional capability; no decision-Alpha evidence.

`main` · [f4d35ce80c55](https://github.com/yicheng123123/TradingAgents-Lite/commit/f4d35ce80c55162e4882fda27cbcb96e53f54089) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/f4d35ce80c55162e4882fda27cbcb96e53f54089/results/a2-memory-local-001/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/f4d35ce80c55162e4882fda27cbcb96e53f54089/tradingagents_lite/memory_benchmark.py)

## A2 V2

30 warm-up, 34 calibration, 36 validation; rankers and C0–C4 context variants. Sparse contrast supports retaining E0/R4/C1.
Optional, not enabled for H1/H2.

`experiment/a2-v2-memory-optimization` · [554ee411455f](https://github.com/yicheng123123/TradingAgents-Lite/commit/554ee411455fe0b29d425419488da62fa27b5a0d) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/554ee411455fe0b29d425419488da62fa27b5a0d/results/a2-memory-v2/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/554ee411455fe0b29d425419488da62fa27b5a0d/results/a2-memory-v2/COMMANDS.md)

## A3 Offline

20 offline D1/D2 cases and 60 matched F0/F1 fault conditions. Calls 40→18; recovery completion 5/60→45/60.
Harness retained. D2 is demonstrative only.

`main` · [7435e2a73a95](https://github.com/yicheng123123/TradingAgents-Lite/commit/7435e2a73a95729494d4fd3510baae132e49b9e1) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/7435e2a73a95729494d4fd3510baae132e49b9e1/results/a3-offline-001/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/7435e2a73a95729494d4fd3510baae132e49b9e1/tradingagents_lite/a3_benchmark.py)

## FinanceBench V2

99 public QA items, 396 real FB0–FB3 instances. FB1 46/99 vs FB2 68/99 accuracy.
Independent Agentic RAG benchmark.

`main` · [c52b494a0954](https://github.com/yicheng123123/TradingAgents-Lite/commit/c52b494a0954e22b20f4d28ad2ef71160ecaf761) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/c52b494a0954e22b20f4d28ad2ef71160ecaf761/docs/financebench-v2-formal-report.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/c52b494a0954e22b20f4d28ad2ef71160ecaf761/docs/financebench-v2-protocol.md)

## Counterfactual V2

Synthetic CF0 fixed vs CF1 dynamic retrieval, Development fixes and independent scoring. Original failures and repaired Development results are archived.
Separate diagnostic, not a decision configuration.

`main` · [341c4414cb9e](https://github.com/yicheng123123/TradingAgents-Lite/commit/341c4414cb9e4cccc12dc2909e98183ef8479f94) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/341c4414cb9e4cccc12dc2909e98183ef8479f94/docs/counterfactual-phase2.2-b-report.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/341c4414cb9e4cccc12dc2909e98183ef8479f94/tradingagents_lite/counterfactual_runner.py)

## Counterfactual Private Test protocol

20-case authorized private-test protocol, protocol and freeze metadata are public. Labels and raw predictions are local.
No private score is inferred from the public protocol.

`main` · [341c4414cb9e](https://github.com/yicheng123123/TradingAgents-Lite/commit/341c4414cb9e4cccc12dc2909e98183ef8479f94) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/341c4414cb9e4cccc12dc2909e98183ef8479f94/docs/counterfactual-phase2.3.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/341c4414cb9e4cccc12dc2909e98183ef8479f94/docs/counterfactual-phase2.3.md)

## Pilot 20

T0–T4, 98/100 success. T2 selected for Development; Memory did not establish decision benefit and T4 failed the P95 gate.
T1/H1 and T2/H2 kept for final comparison.

`experiment/final-agent-pilot` · [0f618961c20a](https://github.com/yicheng123123/TradingAgents-Lite/commit/0f618961c20a4e6bcff2975b846b117c3830e7a9) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/0f618961c20a4e6bcff2975b846b117c3830e7a9/results/final-agent-pilot-001/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/0f618961c20a4e6bcff2975b846b117c3830e7a9/results/final-agent-pilot-001/COMMANDS.md)

## Development 80

240 predictions, 238 successes, two paid timeout failures. T2−T1 +4.1 bp overall and −1.9 bp on the 60 additional tasks. Both CIs span zero.
H2 remained a research candidate.

`experiment/final-agent-pilot` · [b13fd5e24599](https://github.com/yicheng123123/TradingAgents-Lite/commit/b13fd5e24599a4df941d858031cf5b04568e8edf) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/b13fd5e24599a4df941d858031cf5b04568e8edf/results/final-agent-development-001/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/b13fd5e24599a4df941d858031cf5b04568e8edf/results/final-agent-development-001/COMMANDS.md)

## Final Holdout 100

H0/H1/H2, all 300 successful, 0 recorded PIT violations. H2−H1 +7.4 bp, 95% CI [−20.3, +32.0] bp.
H1 default; H2 research. RAG increment not established.

`experiment/final-agent-pilot` · [d87f0f889128](https://github.com/yicheng123123/TradingAgents-Lite/commit/d87f0f88912858c904779e5f4ed1645ec2daba94) · [Original report](https://github.com/yicheng123123/TradingAgents-Lite/blob/d87f0f88912858c904779e5f4ed1645ec2daba94/results/final-agent-holdout-001/REPORT.md) · [Original reproduction entry](https://github.com/yicheng123123/TradingAgents-Lite/blob/d87f0f88912858c904779e5f4ed1645ec2daba94/results/final-agent-holdout-001/COMMANDS.md)

## Interrupted Development segments

- [Original timeout and budget stop](https://github.com/yicheng123123/TradingAgents-Lite/blob/ac1b3b86978a7b1550508139e77b9dac988a1b27/results/final-agent-development-001/REPORT.md)
- [R1 second timeout](https://github.com/yicheng123123/TradingAgents-Lite/blob/16bdf71928bc8e5c80e143ceb915936b94538e7e/results/final-agent-development-001/REPORT.md)
- [R2 remaining-work budget and timeout policy](https://github.com/yicheng123123/TradingAgents-Lite/blob/b13fd5e24599a4df941d858031cf5b04568e8edf/results/final-agent-development-001/r2-protocol-amendment.md)

## Archived branch tips

The [remote branch archive register](archive/experiment-branches.md) lists every former experiment branch, its annotated tag, full SHA and exact reproduction entry. The original frozen reports and adjacent artifacts above remain available by SHA and through their archive tag histories.

## A1 V8 · Financial LoRA reranker

Final public result of 75.93% Page Recall@5 on 99 FinanceBench questions, with 93.43% Candidate Oracle@5. Pilot Development and the public replay use separate splits. Retrieval research is complete.

[Archive tag](https://github.com/yicheng123123/TradingAgents-Lite/tree/archive/a1-v8-lora-reranker) · [Frozen commit](https://github.com/yicheng123123/TradingAgents-Lite/commit/4b0fd6d86ccda02f2281b38483646764c030ba36) · [Final report](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/REPORT.md) · [Reproduction](https://github.com/yicheng123123/TradingAgents-Lite/blob/4b0fd6d86ccda02f2281b38483646764c030ba36/results/a1-v8-lora-reranker/COMMANDS.md)
