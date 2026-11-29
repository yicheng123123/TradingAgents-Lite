# Repository inventory

Tracked Git blobs only. Sizes are uncompressed; duplicate groups use exact blob identity. **A** runtime, **B** user entry/config, **C** experiment sources and task specifications, **D** results selected for readers, **E** other experiment artifacts, **F** tests, **G** docs/assets, **H** files excluded for privacy or local state. The [original tracked-path catalog](archive/tracked-paths.tsv) classifies both pre-cleanup trees.

## main · 341c4414cb9e4cccc12dc2909e98183ef8479f94

tracked **269**, root files **9**, core runtime Python **30**, package Python incl compatibility/CLI **60**, experiment report/artifact files **88**, docs files **68**, test modules **20**, duplicate copies beyond first **1**, files above 100 KiB **31**, files above 1 MiB **2**.

| Directory | Files | Bytes |
|---|---:|---:|
| `(root)` | 9 | 237,019 |
| `.streamlit` | 1 | 190 |
| `docs` | 68 | 3,222,101 |
| `results` | 88 | 7,528,019 |
| `tasks` | 19 | 307,039 |
| `tests` | 23 | 218,024 |
| `tradingagents_lite` | 61 | 793,423 |

Classes A–H: A=30, B=21, C=36, D=16, E=72, F=23, G=71, H=0.

Largest five:

- `results/a1-rag-local-001/public-four-mode-queries.jsonl` (3,204,081 bytes)
- `results/a3-offline-001/cases.jsonl` (1,092,157 bytes)
- `results/data-expansion-v2-sec-live-003/sec-documents.jsonl` (451,205 bytes)
- `results/a1-rag-local-001/public-bm25-queries.jsonl` (422,365 bytes)
- `results/a1-rag-local-001/pilot-queries.jsonl` (291,851 bytes)

Identical blob groups:

- `results/b0-development-001/tasks.jsonl`, `results/b0-development-001/trajectory.jsonl`

## final · d87f0f88912858c904779e5f4ed1645ec2daba94

tracked **414**, root files **9**, core runtime Python **32**, package Python incl compatibility/CLI **70**, experiment report/artifact files **207**, docs files **68**, test modules **25**, duplicate copies beyond first **4**, files above 100 KiB **37**, files above 1 MiB **2**.

| Directory | Files | Bytes |
|---|---:|---:|
| `(root)` | 9 | 237,019 |
| `.streamlit` | 1 | 190 |
| `docs` | 68 | 3,222,101 |
| `results` | 207 | 9,285,509 |
| `scripts` | 11 | 210,646 |
| `tasks` | 19 | 307,039 |
| `tests` | 28 | 247,401 |
| `tradingagents_lite` | 71 | 881,241 |

Classes A–H: A=32, B=21, C=55, D=25, E=182, F=28, G=71, H=0.

Largest five:

- `results/a1-rag-local-001/public-four-mode-queries.jsonl` (3,204,081 bytes)
- `results/a3-offline-001/cases.jsonl` (1,092,157 bytes)
- `results/data-expansion-v2-sec-live-003/sec-documents.jsonl` (451,205 bytes)
- `results/a1-rag-local-001/public-bm25-queries.jsonl` (422,365 bytes)
- `results/final-agent-development-001/remaining-budget-audit.json` (408,744 bytes)

Identical blob groups:

- `results/b0-development-001/tasks.jsonl`, `results/b0-development-001/trajectory.jsonl`
- `results/final-agent-development-001/phase-3.2-r1-stop/r1-stop-audit.json`, `results/final-agent-development-001/r1-stop-audit.json`
- `results/final-agent-development-001/phase-3.2-r1-stop/r1-system-stop.json`, `results/final-agent-development-001/r1-system-stop.json`
- `results/final-agent-development-001/r2-fault-events.jsonl`, `results/final-agent-holdout-001/fault-events.jsonl`

## Fetched archives

- `origin/experiment/a1-retrieval-v2` at `7249c9eb3e0b8cbc7eb57a1f69a289613a7f8662` (269 tracked files).
- `origin/experiment/a1-retrieval-v3` at `ee7998438ffeee4d786eed46dcb925d1798afaf9` (289 tracked files).
- `origin/experiment/a1-retrieval-v4-embedding` at `8b561a9d28b23aba73f2ecb900b1e757f89c8027` (300 tracked files).
- `origin/experiment/a1-v5-context-compression` at `9e659536eba66baa97f3ff868ed678160f79a7bd` (314 tracked files).
- `origin/experiment/a1-v5.1-compression-diagnosis` at `6d9e99f042e456b6bd5be0482c0a4a9b8db6dcdc` (327 tracked files).
- `origin/experiment/a1-v6-financial-retrieval` at `1b2eab0486e8faa114779f4e06febf04e832e8f0` (332 tracked files).
- `origin/experiment/a2-v2-memory-optimization` at `554ee411455fe0b29d425419488da62fa27b5a0d` (298 tracked files).
- `origin/experiment/final-agent-pilot` at `d87f0f88912858c904779e5f4ed1645ec2daba94` (414 tracked files).

The original main checkout had untracked local experiment output and was left untouched. Detached A0, A0.5, A1, A2 and B1 checkouts were inspected by SHA and retained. The [migration map](repository-migration.md) records source and artifact destinations.

## Before/after summary

| Measure | Original main | Final experiment archive | v1.0 candidate |
|---|---:|---:|---:|
| Tracked root files | 9 | 9 | 11 |
| Core runtime Python files (class A) | 30 | 32 | 34 |
| Package Python files, all | 60 | 70 | 66 |
| Tracked result files, including curated reports | 88 | 207 | 34 |
| Files under docs/ | 68 | 68 | 56 |
| Identical duplicate copies beyond first | 1 | 4 | 1 |
| All tracked files | 269 | 414 | 244 |
| Files > 100 KiB | 31 | 37 | 5 |
| Files > 1 MiB | 2 | 2 | 0 |
| Test modules | 20 | 25 | 26 |

Original final experiment and candidate core collection: **281 → 285** (all original IDs retained). See the [test report](release-test-report.md) for full outcomes.

## Candidate directory distribution

Byte counts below were sampled from the index at audit time, before appending this inventory section.

| Directory | Files | Bytes |
|---|---:|---:|
| `(root)` | 11 | 232,035 |
| `.streamlit` | 1 | 190 |
| `benchmarks` | 17 | 71,456 |
| `docs` | 56 | 743,742 |
| `experiments` | 25 | 289,452 |
| `results` | 18 | 211,234 |
| `scripts` | 1 | 253 |
| `tasks` | 19 | 307,039 |
| `tests` | 29 | 252,467 |
| `tradingagents_lite` | 67 | 824,119 |

Largest candidate files:

- `uv.lock` (208,852 bytes)
- `docs/screenshots/v2/research.png` (163,227 bytes)
- `docs/screenshots/v2/agent-trace.png` (126,507 bytes)
- `tasks/data-expansion-v3/sources/sec.json` (113,700 bytes)
- `docs/archive/path-map.tsv` (111,713 bytes)

## Source and integrity checks

The candidate static audit parsed 114 Python files and 1,210 import edges. The named profile and demo modules have no import dependency on archived experiment packages. The original CLI modules still resolve, and legacy freeze tests run against the byte-identical runner and fixture. The checked-in test collection adds four profile cases. See the [merge audit](merge-audit.md).
