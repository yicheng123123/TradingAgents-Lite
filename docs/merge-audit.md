# v1.0 merge audit

Candidate branch `release/v1.0` starts from `origin/main` at `341c4414cb9e4cccc12dc2909e98183ef8479f94`. The final experiment is preserved at the annotated `archive/final-agent-pilot` tag, which peels to `d87f0f88912858c904779e5f4ed1645ec2daba94`.

## Checks

- Core model, prompts, thresholds, source data and settlement algorithms retain their original definitions. Named Basic and RAG profiles match the frozen Predictor’s Mock requests and decisions. Memory and Debate remain opt-in. No live evaluation or re-tuning was performed.
- The original task files, licensed notices, freeze fixture and fingerprint-dependent protocols retain their original bytes. The historical runners retain byte-identical source in new locations and their original commits remain the reproduction entry.
- Archived documents and results are replaced by verified fixed-SHA links and selected aggregates. Runtime/UI and legacy test fixtures remain addressable at their compatibility paths.
- History scan covered known credential formats, SQLite magic and prohibited private-label/model path names. It found no matching blobs in the fetched remote/tag scope. This is a signature check with the usual limitations. No local ledger, cache, weights, credential file, raw private output or scoring labels enter the release index.
- [Test verification](release-test-report.md), [path inventory](repository-inventory.md), and [asset and experiment index](experiment-index.md) provide the reviewed evidence. A few exact archived protocol and sandbox source strings still describe the original machine layout; those bytes remain scoped to historical reproduction.

## Publication procedure

The release uses the existing pull request and a regular merge commit. All former experiment tips are protected by their individually verified annotated tags. The [archive register](archive/experiment-branches.md) records the original SHAs, reports and reproduction paths. Remote branch cleanup is conditional on the merge result, the current source branch tips and those verified tag destinations.

Tag `v1.0.0` belongs to the final reviewed `main` commit. See the [release notes](../RELEASE-NOTES.md).
