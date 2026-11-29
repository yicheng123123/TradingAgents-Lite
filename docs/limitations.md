# Limitations

- This is historical research. The decision metric uses price returns and does not include sizing, fill execution, slippage, fees or real portfolio results.
- Point-in-time projection controls what tools expose. It cannot identify the supplier model's full training or update boundary. Retrospective vendor snapshots can have revisions.
- Citation validity verifies source identity, visibility and time eligibility. Semantic support and numerical correctness require separate evaluation.
- Public FinanceBench retrieval was re-evaluated across several variants. The best V6 Recall@5 was not used by H2. FinanceBench dynamic retrieval and final-decision fixed-query S3 answer different questions.
- Pilot and the full Development set overlap. The additional 60 and Holdout are reported separately. Holdout did not establish a reliable H2 improvement. Memory did not establish a decision benefit; Debate failed the Pilot latency gate.
- The package and synthetic Mock demo are usable without data downloads. Complete historical reproductions require original data, approved credentials for paid paths, local model weights and index versions. Holdout predictions additionally require the historical Linux Landlock environment.
