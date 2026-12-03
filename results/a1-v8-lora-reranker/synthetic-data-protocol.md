# A1-V8 Evidence-first Synthetic Queries Protocol

Status: frozen before PDF acquisition and query generation. Issuer assignments and hashes are in issuer-split.json. This Pilot route replaces external FinQA/TAT-QA page back-mapping as a prerequisite; earlier audits remain preserved and unchanged.

## Frozen source rules

Use one FY2024 Form 10-K annual-report PDF per Pilot issuer, from the issuer's own Investor Relations domain or an official SEC-hosted PDF. No mirrors. Confirm cover/filing identity, fiscal period, CIK, accession/report identity and subsidiary disclosures. Unclear identity or unresolved cross-partition ownership means exclude that report before creating queries; no substitution after generation starts.

The issuer split is 10 Pilot Train, 5 Pilot Dev, 20 expansion Train, 5 expansion Dev, and 30 independent Test. Train, Dev and Test are disjoint by CIK and screened against all 150 FinanceBench source rows / 32 issuer labels, including historical aliases and known acquisitions. The independent Test is frozen as issuer assignments only: no Test PDFs, questions, evidence labels, retrieval results or answers are collected.

Preserve all earlier FinQA/TAT-QA and ADI audits, V7 freeze and 14,646 V7 Query-Page inputs unchanged.

## Evidence and query generation

Record ticker, CIK, fiscal year and year end, official source URL, filing/accession, download time, source PDF SHA-256, page count, terms/license URL or not stated, parser version and exclusions. SEC Company Facts may cross-check facts, period, unit and accession; it cannot replace PDF evidence. Keep original PDFs and full page text local and untracked.

Locate statements of operations, balance sheets, cash-flow statements, segment information, MD&A and notes. Target 200 Train and 50 Dev queries. Frozen type quotas for both partitions: direct metric 20%, cross-year comparison 20%, growth 20%, ratio 20%, period distinction 10%, multi-page evidence 10%. These are targets, not permission to invent data; report any unmet quota.

Generate questions deterministically from source values and spans, using local code/templates only; no paid GLM or LLM-authored historical narrative. Save opaque query ID, issuer, question, source PDF hash, page(s), evidence offsets, metric, period, unit, answer/calculation, query type, template ID, generator version and verification state. Full source spans and query-label datasets stay in ignored local storage; public reports contain only hashes and aggregates.

Recompute calculations independently with Decimal, preserving sign, units and period. Search the entire report for alternative valid support pages; all valid alternatives are positive. Ambiguous or partial support is uncertain and never a negative. Keep programmatic verification separate from human review; report actual manual sample and decisions.

## Hard negatives and training gate

For each query run frozen V7 P4-hybrid/100 retrieval and the original Qwen3-Reranker on the same issuer report. Select 2-3 negatives only after report-wide support search. Store candidate rank/score, page, report hash and reason: wrong fiscal year, similar metric, annual/quarter/YTD, statement type, segment/consolidated, or mention-only. Uncertain pages are excluded from pairwise loss. Do not modify the 14,646 V7 inputs.

Do not train until source identity/evidence and calculations pass, all-report alternate support search is complete, negatives are audited, and issuer/query/evidence overlap checks pass. Train from frozen Base weights and a fresh Adapter. Run exactly 20 real optimizer steps on Pilot Train for resource preflight. Dev is evaluation only.

## Privacy and scope

GLM calls/tokens must remain zero. Do not commit source PDFs, full page text, evidence spans, query-label datasets, or any independent-Test contents. Independent Test is not accessed.
