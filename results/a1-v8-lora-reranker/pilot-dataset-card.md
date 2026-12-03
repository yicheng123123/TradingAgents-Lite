# A1-V8 Pilot Dataset Card

## Scope and split

This card describes only the Pilot partitions. Issuers were frozen before question generation and are disjoint by issuer: Pilot Train has 10 companies and 200 queries; Pilot Dev has 5 companies and 50 queries. The separate 30-issuer Test list is not used to collect or inspect PDFs, labels, or queries in this Pilot.

Both partitions are generated evidence-first from official financial-report PDFs. Deterministic templates turn extracted, source-backed facts into natural-language queries. The actual queries, answer values, seeds, PDF text, and authoring files remain in ignored local data and are not part of this repository.

## Query composition

| Type | Train | Dev |
| --- | ---: | ---: |
| Single metric | 40 | 10 |
| Cross-year comparison | 40 | 10 |
| Growth calculation | 40 | 10 |
| Ratio calculation | 40 | 10 |
| Period distinction | 20 | 5 |
| Multi-page evidence | 20 | 5 |
| **Total** | **200** | **50** |

All 200 Train queries and all 50 Dev queries use the deterministic evidence-first template generator. Normalized question comparison found 0 duplicate records in either partition.

## Evidence and label checks

The accepted corpus covers 15 Pilot issuers. The local page cache contains 3,121 non-empty PDF pages. Each query retains source PDF SHA-256, filing/accession metadata, source offsets, metric, period, unit, support-page references, and a deterministically recomputable answer.

An independent audit module, separate from the generator, recomputed 250/250 answer formulas and verified 618/618 source-offset spans against the cached PDF text. A stratified manual query review inspected 12 queries, one per query type in each partition. Nine source spans also received visual PDF-page checks, including the PDF text-extraction exceptions and a balance-sheet label. The other 238 generated queries are not marked as manually reviewed; they remain pending additional human spot checks.

V1 hard-negative mining was sampled across three reason groups (9 candidates). Visual inspection confirmed one apparent unrelated high-rank page actually contained supporting net-income values because the extracted text layer was corrupted. V1 remains archived and is not used for training. V2 re-screened the same cached candidates without reranking: the generic text-quality threshold flagged 54 of 3,121 pages and 511 candidate occurrences as uncertain; each of the 200 Train queries retained 3 screened negatives (600 pairs). Eight other sampled candidates were text-screened as non-supporting but not visually checked. Partial-support, alternative, metric/value-match, and encoding-ambiguous candidates are excluded from negative loss. Residual false-negative risk remains, and full human review is pending.

## Isolation and use limits

Only Pilot Train and Pilot Dev are read by the generator, independent label audit, retrieval index builder, mining runner, and Dev evaluator. Agent-facing reranker inputs contain the question and retrieved candidate text only; Gold values, support labels, seeds, and other query records are not passed to the model. No independent Test material or V3 Holdout is opened.

The source PDF cache and query files are local-only. Public result files may contain aggregate counts, hashes, metrics, and non-sensitive configuration metadata, but not question text, Gold values, source excerpts, PDF bodies, or seeds.

## Limitations

The sample is small and issuer-specific. Template-generated wording may be less diverse than analyst-authored queries. The text layer is imperfect for some PDFs; manually transcribed or visually checked exceptions are identified in the private source manifest. Formula correctness and source-span matching do not replace a full human review of every question and evidence set.

The real local resource preflight completed 20 optimizer steps and verified a fresh-instance checkpoint recovery. A one-epoch run completed 50 updates on 200 Train queries / 600 pairs, followed by a same-candidate-pool Base-versus-LoRA evaluation on all 50 Dev queries. Dev support-page Recall@5 was 49.00% Base and 79.91% LoRA; this is a small, template-generated Pilot Dev result, not independent generalization evidence. No real GLM request is part of this experiment.
