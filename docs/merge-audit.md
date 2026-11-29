# v1.0 merge audit

Candidate branch `release/v1.0` starts from `origin/main` at `341c4414cb9e4cccc12dc2909e98183ef8479f94`. The final experiment remains reachable on its original branch at `d87f0f88912858c904779e5f4ed1645ec2daba94`.

## Checks

- Core model, prompts, thresholds, source data and settlement algorithms retain their original definitions. Named Basic and RAG profiles match the frozen Predictor’s Mock requests and decisions. Memory and Debate remain opt-in. No live evaluation or re-tuning was performed.
- The original task files, licensed notices, freeze fixture and fingerprint-dependent protocols retain their original bytes. The historical runners retain byte-identical source in new locations and their original commits remain the reproduction entry.
- Archived documents and results are replaced by verified fixed-SHA links and selected aggregates. Runtime/UI and legacy test fixtures remain addressable at their compatibility paths.
- History scan covered known credential formats, SQLite magic and prohibited private-label/model path names. It found no matching blobs in the fetched remote/tag scope. This is a signature check with the usual limitations. No local ledger, cache, weights, credential file, raw private output or scoring labels enter the release index.
- [Test verification](release-test-report.md), [path inventory](repository-inventory.md), and [asset and experiment index](experiment-index.md) provide the reviewed evidence. A few exact archived protocol and sandbox source strings still describe the original machine layout; those bytes remain scoped to historical reproduction.

## Merge and tag recommendation

Review the draft PR while `main` remains stable. If its base moves, recheck the candidate against the new tip before merging. Prefer a squash merge into `main` so the stable branch records one organization change and the original experiments remain on their existing refs. Run the locked portable and full configured tests on the reviewed merge result.

After user approval, create annotated tag `v1.0.0` on the approved `main` commit and use [release notes](../RELEASE-NOTES.md). Keep all eight experiment branches. A later archiving pass may tag their exact SHAs before removing obsolete branch names, only after separate approval. This pass creates neither a merge nor a release.
