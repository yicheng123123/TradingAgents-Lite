# Changelog

## Unreleased

- Archive A1-V7 multi-granularity FinanceBench retrieval results and update the bilingual interview demo. V7 reached 68.01% public Page Recall@5; its research reranker does not change the v1.0 runtime default.

## 1.0.0 (2026-11-30)

- Organize core runtime, user entry points, experiment sources and curated benchmark reports.
- Expose Basic and fixed-query S3 decision profiles with offline equivalence checks. Keep Memory and D2 optional and preserve the independent FinanceBench workflow.
- Add a credential-free Mock CLI and a locked installation path for the Streamlit terminal.
- Preserve historical experiments, failed attempts and original freeze fingerprints via immutable commit references.
- Include the sealed Development and Holdout findings. H1 remains the cost-first default.
