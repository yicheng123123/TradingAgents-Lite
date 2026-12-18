# Quality V8 local runtime

The Streamlit research application and `talite a3` default to `quality_v8`. The existing `rag` profile name is a compatibility alias for Quality V8. `fast_s3` keeps the lighter BM25 + BGE-small + MiniLM R3 path available. There is no automatic fallback: missing or mismatched V8 assets raise `QualityV8ConfigurationError`.

## Frozen retrieval path

`Query → P1 Chunk / P2 Page / P3 Table views → P4-hybrid/100 candidate pages → Qwen3-Reranker-0.6B + frozen Pilot LoRA → page ranking → Top-5 original evidence rows → C1 evidence selection`.

The reranker runs locally in FP16 with the frozen 2048-token cap, batch size 1 and an unmerged adapter. C1 validates citations and selects bounded excerpts. This runtime path does not call GLM; a separately selected Agent LLM backend still uses the existing provider and TokenBudget.

## Pinned model identity

| Asset | Frozen identity |
|---|---|
| Base | Qwen3-Reranker-0.6B · revision `e61197ed45024b0ed8a2d74b80b4d909f1255473` |
| Base weight | `27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b` |
| Pilot adapter weight | `476a63b479de9ec5140417db1ae0f8cab06ab352cbdac5fe647cba549bc6ded0` |
| Adapter config | `b3f15d28cf95d56c0460ba02e6406a12767ed52fcde138e4159659ec54c58ca9` |

The adapter is the one-epoch Pilot trained on 200 queries / 600 pairs for 50 optimizer steps. Its 4.59M trainable parameters use rank 16, alpha 32, dropout 0.05 and q/k/v/o projections. Training and FinanceBench replay results are reported separately from application inference.
## Local assets

Model weights, adapter, indices, PDF-derived text and the manifest are machine-local. They must not be committed or downloaded implicitly. Reuse the previously verified V7/V8 CUDA environment and all frozen source assets; do not install another GPU stack merely to enable this profile.

Create a local manifest by pointing the script at the existing experiment asset roots:

```bash
python scripts/create_quality_v8_manifest.py \
  --v7-root /path/to/tradingagents-a1-v7 \
  --v8-root /path/to/tradingagents-a1-v8 \
  --v3-root /path/to/tradingagents-a1-retrieval-v3 \
  --v4-root /path/to/tradingagents-a1-retrieval-v4 \
  --v6-root /path/to/tradingagents-a1-v6 \
  --peft-runtime /path/to/tradingagents-a1-v8/data/a1-v8/peft-runtime \
  --out /path/to/private-config/quality-v8-assets.json
```

Then set `TALITE_V8_ASSET_MANIFEST` to that file before starting the app. The loader verifies the V7/V8 freeze files, all indexed page arrays, all source SQLite indices, local embedding model fingerprints, base revision and weight SHA-256, and both adapter files. The manifest contains local paths and is intentionally excluded from Git.

For V8 inference, use the already verified CUDA Python environment with the main project importable and the V8 PEFT runtime available on `PYTHONPATH`. The V8 environment validation command is:

```bash
python scripts/validate_quality_v8_runtime.py \
  --frozen-inputs /path/to/a1-v8/data/a1-v8/v7-inputs/test.jsonl \
  --frozen-checkpoints /path/to/a1-v8/data/a1-v8/public-replay-v1/per-query \
  --samples 5
```

It checks five frozen public Top-5 rankings and one ordinary retrieval query. It does not score Gold answers, run FinanceBench, call GLM or write results into the repository.

## Scope and cutoff

The bundled frozen V8 page corpus is the `financebench_public` archive. Its rows are historical proxies eligible from 2026-01-01 and cover only the aliases pinned in the asset manifest. The current Legacy and Development V2 interactive task packs predate that eligibility time; the UI disables V8 for those tasks and explains why. The retriever filters by task cutoff and raises if the corpus has no eligible pages. It never strips the PIT filter or silently switches to S3. Use `fast_s3` for the existing older task packs until a compatible, independently frozen evidence snapshot is provided.

## Evaluation meaning

The 75.93% Page Recall@5 result is the frozen V8 reranker replay over 99 repeatedly used public FinanceBench questions and the frozen V7 P4 candidate inputs. It is not end-to-end Agent accuracy, a new independent test, or evidence that the current task packs can all be served by the V8 corpus. Candidate Oracle@5 is a label-dependent upper bound, not a deployed ranking method.
## Integration validation

The isolated mainline integration was run on an RTX 4060 Laptop. The local Base and Adapter matched the pinned hashes, five frozen public sample Top-5 rankings matched exactly, and one ordinary MSFT query returned five rows from 100 P4 candidates. The existing Mock Agent workflow passed seven profile tests. GLM requests and tokens were zero. The measured runtime snapshot is in [quality-v8-runtime-validation.json](quality-v8-runtime-validation.json).

A complete Agent task using a real V8 retrieval result was not run: the available Legacy and Development V2 packets are pre-cutoff and the repository does not include the V3 market/evidence snapshots needed to construct an eligible task. That remains an explicit data-availability limitation, not a model-load failure.