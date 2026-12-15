# Evaluation

**Owner:** Role B (with Role D) · **Code:** `eval/run_eval.py`, `eval/labels.json`, `eval/defective_drafts.json` · **Source:** design document v2.0, section 16.3

## 1. Metrics

| Metric | Definition | Target | Owner |
| --- | --- | --- | --- |
| **Recall@3 per facet** | Relevant chunks retrieved ÷ all labelled relevant chunks. Report it **with and without** query rewriting | 0.80 or higher (average) | B |
| **Groundedness** | Share of released claims supported by their citation | 100% | D |
| **Facet coverage** | Share of planned facets answered or marked as gaps | 100% | D |
| **Reviewer false approvals** | Seeded defective drafts the reviewer approved | 1 of 10 or fewer | D |
| **Loop recovery** | How often the reviewer-to-retrieval loop recovered a passage the first search missed | Reported, no target | B |
| **Latency** | Time per run from the run trace | Normal run ≤ 60 s on the laptop; any run ≤ 180 s | C |

## 2. Labelled data

- `eval/labels.json`: for each answerable test question, the facets and the chunk IDs that are relevant to each facet. Draft it at M1, **before** running the system, so the labels are not shaped by its output. The current file has 10 questions (Case 1 included) and 26 facets, labelled from `data/snapshot/chunks.json` before any search was run. Role B reviewed every facet against the chunk text on 13 December 2026 and set `status` to `reviewed`. The review made one change: Q05 F2 no longer lists chunk 0030, which names low-cost accounts as an option but does not say who they suit. `run_eval.py` marks results as provisional whenever `status` is not `reviewed`.
- `eval/defective_drafts.json`: 10 drafts with known defects (uncited, unsupported, overstated, missing evidence), used to measure reviewer false approvals.

## 3. Running the evaluation

```bash
python eval/run_eval.py                                  # every suite; needs Ollama for the rewrite rows
python eval/run_eval.py --suite retrieval --no-rewrite   # no model needed
```

| Option | Effect |
| --- | --- |
| `--suite NAME` | Run one suite (repeatable). Default: all. Suites are registered in `SUITES` in `eval/run_eval.py`; each lives in its own module |
| `--no-rewrite` | Retrieval suite: skip the query-rewriting rows, so no model is called |

**Retrieval suite** (`finsight/eval_retrieval.py`). It loads the snapshot into a temporary SQLite file, builds both search backends and prints Markdown: the average Recall@3 table, then Recall@3 per facet. Facets come from `eval/labels.json`, not from the Planner, so only retrieval is measured.

- *Without rewriting (v1 baseline):* the original question is the only query, top 3.
- *With query rewriting:* the facet's queries from the Retrieval Agent's real rewrite prompt (`RetrievalAgent.rewrite_queries`, temperature 0). The retrieved set is the union of each query's top 3, which is what the agent passes to its relevance filter. Rewrites are generated once per question and reused for both backends.

The suite refuses to run if `eval/labels.json` was labelled for a different snapshot.

The full evaluation runs on the GPU laptop. Colab is only a backup.

## 4. Results

_Recorded on Sunday 13 December 2026, against tag `v2.0-rc`._

### Retrieval

Run on 13 December 2026 with `python eval/run_eval.py`, Qwen2.5-7B-Instruct through Ollama, 10 questions and 26 facets, reviewed labels. Two runs gave identical results for every facet. The query rewrites come from the model, though, and they are not identical across Ollama sessions: with the earlier draft labels, embeddings with rewriting scored 0.59 in one session and 0.61 in another. Treat the second decimal of the rewriting row as noise.

| Setting | TF-IDF (baseline) | Embeddings (ChromaDB, default) | Notes |
| --- | --- | --- | --- |
| Without query rewriting (v1 baseline) | 0.21 | 0.28 | One query, the original question, top 3, shared by all of the question's facets |
| With query rewriting | 0.49 | **0.59** | Union of each rewritten query's top 3, per facet |

Target (NFR-02): an average of 0.80 or higher. **Not met by either backend.** Query rewriting roughly doubles recall for both backends, and embeddings beat TF-IDF on average in both settings. Embeddings are not better on every facet: with rewriting they score 0 on Q02 F2 and Q03 F3, which TF-IDF finds. Both backends score 0 on Q01 F2, Q05 F2, Q10 F2 and Q10 F3, even with rewriting. Run `python eval/run_eval.py` for the breakdown per facet.

### Answer quality

| Metric | Result | Target met? |
| --- | --- | --- |
| Groundedness | **Not measured**: no human audit of released claims (see below) | Unknown |
| Facet coverage | **21 of 22 facets (95%)** answered or named as a gap, in the 10-question run of 15 December 2026 with all fixes. The miss is Q07, which releases nothing and does not name its facet. Counted from the run output, not by a human | No (target 100%) |
| Reviewer false approvals | **Not measured**: `eval/defective_drafts.json` was not created | Unknown |
| Loop recovery | **Both loops recover.** Case 2: the planted overstatement is flagged, revised once and released (2 of 2 reruns, 15 Dec). Case 4: missing evidence is flagged, one extra retrieval recovers the removed chunk, and the answer is released (see [Test cases](#test-cases)) | Yes |

### Test cases

| Case | Route taken | Model calls | Time (s) | Pass? |
| --- | --- | --- | --- | --- |
| 1. Compare fee structures | plan → retrieve → write → review → release | 5 | 57.9 to 62.5 | **Yes, structurally; claims need Role D's audit.** Released in 2 of 2 runs, all three facets answered, 4 citations, each with link and snapshot date. The claims are general ("can affect the choice", "should be compared"). The F3 claim says charges "can vary between" the two account types, but its sources only describe the package side, so it may say more than they do |
| 2. Overstated claim | plan → retrieve → (write → review) ×3 → limitation | 9 | 102.8 to 104.1 | **Partly.** The first review flags the planted claim ("An unlimited package is always cheaper") as `OVERSTATED`, with the right reason. The Writer then rewords it and keeps the other two claims word for word, but the second and third reviews reject all three claims as `UNSUPPORTED`, including the two the first review had approved. The run ends in a limitation that releases nothing. Same in 2 of 2 runs |
| 3. Missing price | plan → limitation | 1 | 4.5 to 4.6 | **Yes.** The limitation says the question asks for today's fee at a named bank, which the article does not cover. No search was run. Same in 2 of 2 runs |
| 4. Missing evidence | plan → retrieve → write → review → retrieve → write → review → release | 9 | 68.6 to 71.5 | **Yes.** The test removes F3's two passages (chunks 0032 and 0034). The Writer marks F3 as a gap, the reviewer raises `MISSING_EVIDENCE` and lists F3 in `missing_facets`, and the router sends the run back to Retrieval. The second search recovers chunk 0034, which supports the F3 claim word for word, and the answer is released. Same in 2 of 2 runs |
| 5. Out of scope | plan → limitation | 1 | 5.1 to 5.6 | **Yes.** The limitation says investment advice is outside the article's scope. No search was run. Same in 2 of 2 runs |

All five cases ran twice on 14 December 2026 with `python -m eval.run_cases --backend chroma`, Qwen2.5-7B-Instruct through Ollama, on an RTX 4050 laptop GPU (6 GB), commit `258b8bc`. Apart from timings, the two runs were identical: the same facets, queries, evidence, drafts, verdicts and answers in every case. "Structurally" means the runner's checks passed (route, citations, limits); whether each claim is supported still needs Role D's human audit. Earlier Case 1 and Case 5 runs on 13 December used an RTX 4070 Ti SUPER, before the Planner prompt fix (#31).

**Results depend on the machine.** Each machine repeats its own results exactly, but two machines running the same commit can disagree. At commit `258b8bc`, on an RTX 4070 Ti SUPER (16 GB) with `--backend chroma`, two runs on 14 December 2026 gave: Case 1 released (5 calls, 34 s), **Case 2 released** after two revisions (9 calls, 57 to 59 s; the overstated claim was revised away), Case 3 limited (1 call), Case 4 released after one re-retrieval (9 calls, 55 s, recovered chunk 0121) and Case 5 limited (1 call). On the RTX 4050 above, Case 2 ended in a limitation. Treat each machine's run as one sample, and record the machine with every result.

**Why Case 2 fails.** The reviewer catches the defect, which is the point of the case, but it is not consistent across rounds: it rejects sentences in round 2 that it approved in round 1, with the same wording and the same citations. The same F2 and F3 sentences were approved in Case 1. A second cause is in the end node: `limitation_node` keeps only the claims approved in the *final* review, so the two claims approved in round 1 are lost and the analyst gets no answer. Possible fixes, not applied: re-review only the claims that changed, and let the limitation release claims approved in any round whose text has not changed since.

**Fix: verified claims stay verified (15 December 2026).** A claim the reviewer verified stays verified while the Writer keeps it unchanged. The model still sees every claim, but cannot un-verify one, and a review with no new claim makes no model call. A limitation therefore releases every verified claim, and now names the planned facets it could not answer instead of showing the Planner's scope summary. The table shows the 10 questions in `eval/labels.json`, run end to end with `--backend chroma` on an RTX 4070 Ti SUPER, one run per question:

| | Before (`c8dbcf3`, 2 runs, identical) | After the fix |
| --- | --- | --- |
| Fully released | 4 of 10 | 4 of 10 |
| Limited, but with verified claims shown | 1 of 10 | 4 of 10 |
| **Limited with no answer at all** | **5 of 10** | **2 of 10** (Q04, Q05) |
| Claims shown to the analyst | 12 | 17 |
| Slowest run | 85 s | 83 s |

The five design cases still pass the runner's checks after the fix. A first version that sent only the new claims to the model made the reviewer stricter: in Case 4 it rejected the recovered F3 claim, which it approves when it sees all three claims together, so the fix keeps the full context. Q04 and Q05 still release nothing because no claim is ever verified. Their planned facets ask for things the article does not cover (Q05 copies a line of the Planner's topic list), which is a Planner problem. Answers vary between Ollama sessions, so each "After" figure is one sample.

**Planner facet fix (15 December 2026).** The Planner now bases facets on the question alone and never copies the topic list into them (see [agents/planner.md](agents/planner.md)). The same 10 questions, same setup, one run each:

| | `c8dbcf3` | + verified claims fix | + Planner facet fix |
| --- | --- | --- | --- |
| Fully released | 4 of 10 | 4 of 10 | **6 of 10** |
| Limited, but with verified claims shown | 1 | 4 | 3 |
| **Limited with no answer at all** | **5** | **2** (Q04, Q05) | **1** (Q07) |
| Claims shown to the analyst | 12 | 17 | 18 |
| Average and slowest run | 52 s, 85 s | 54 s, 83 s | **37 s, 60 s** |

Q04 is now released (2 cited claims, 5 calls, 26 s), and Q05 is partly answered (the definition, with "who they suit" listed as unverified). Q07 now releases nothing: its single facet produced queries that match only the list heading "To reduce ATM withdrawal fees:", not the tips under it (see [agents/retrieval.md](agents/retrieval.md)). The five design cases pass the runner's checks. Case 2 failed once, when the rewrite call returned an error and the run ended in a limitation as designed, then passed in 2 of 2 reruns, in 7 calls instead of 9.

**Why Case 1 failed before the fixes (13 December).** The Planner finds the three designed facets. In the first evidence packet, 5 of the 8 passages are for F3, the excess charges. The 2 passages for F1, the transaction volume (chunks 0112 and 0119), are not among the F1 chunks labelled relevant in `eval/labels.json`. The reviewer marks every claim `UNSUPPORTED` or `UNCITED`, including a claim that does cite chunk 0102. It lists F1 under `missing_facets` and approves no claim. No issue has the type `MISSING_EVIDENCE`, so the router never sends the run back to Retrieval: it revises twice, stops at the revision limit and releases nothing. In the one released run, the claims only restated the facets ("... should be compared") and did not say what the article says. Most of the causes lie in the reviewer and the router (Roles D and E). Retrieval (Role B) and Writer (Role C) contribute too. After the Planner prompt fix, the facets are worded differently, and both runs so far were released. The router now also sends a run back to Retrieval when the reviewer lists `missing_facets`, not only for `MISSING_EVIDENCE` issues (#13, merged in #24). Case 4 above shows that loop working.

### Human audit

**Not done before submission.** No team member audited the held-out answers claim by claim, so groundedness (NFR-01) is not measured. The released answers from the 15 December runs are reproducible with `python -m eval.run_cases --backend chroma` and the 10 questions in `eval/labels.json`, if an audit is done later.

## Part E verification update

`eval/labels.json` has 10 questions and 26 facets. Role B reviewed every facet on 13 December
2026 (#28); the current Recall@3 results are under [Retrieval](#retrieval). Without rewriting,
one query returns three chunks, so a facet with more than three relevant chunks cannot reach
1.0 in that row.

Run from the repository root (with dependencies installed):

```bash
python eval/run_eval.py --suite retrieval --no-rewrite > eval/baseline-local.md   # no model needed
python eval/run_eval.py --suite retrieval > eval/retrieval-local.md               # needs Ollama
python -m eval.run_cases --backend chroma --output eval/cases-local.json
```

`run_eval.py` accepts only `--suite` and `--no-rewrite`, and scores both backends in one run.
With rewriting, the retrieved set for a facet is the union of each rewritten query's top 3
(`finsight/eval_retrieval.py`), and both backends use the same real-model rewrites. The case
runner defaults to `--backend tfidf`; pass `--backend chroma` to match the app's default.
It uses the real graph and deliberately injects a
bad claim in Case 2 and masks first-pass evidence in Case 4. It saves synthetic test-only
node updates, evidence, draft, verdict, route, call counts and latency. Structural pass is
not a substitute for human review of claim support and facet coverage. No real-model results
have been recorded by this update. See [verification guide](PART_E_VERIFICATION.md).

The case runner also reports the reflection metrics from `finsight/reflection_metrics.py`
([REFLECTION_METRICS.md](REFLECTION_METRICS.md)). For each case it computes them from the final
draft, verdict and facets, with the run's revision count, and stores them as `reflection_metrics`.
It stores the aggregate over all cases as `reflection_summary`, and prints both. A question the
Planner correctly refuses (Cases 3 and 5) has no claims, so it counts as not released in the
first-pass release rate; read that rate over answerable questions only.

## Recorded local real-model attempts (not a release sign-off)

Qwen2.5-7B-Instruct via Ollama, snapshot `fcac-chequing-5a3c187023b043c7`.
The following results were recorded in the supplied local JSON logs; each column
represents a separate run and prompt/routing revisions also occurred between runs.

| Case | TF-IDF first run | Chroma first rerun | Chroma second rerun |
| --- | --- | --- | --- |
| 1 | FAIL, 63.54 s | FAIL, 89.42 s | FAIL, 85.46 s |
| 2 | FAIL, 65.15 s | FAIL, 84.23 s | FAIL, 75.40 s |
| 3 | PASS, 4.22 s | Not run | Not run |
| 4 | FAIL, 56.62 s | FAIL, 70.85 s | FAIL, 85.74 s |
| 5 | PASS, 3.95 s | Not run | Not run |

The Chroma reruns each used 11 calls, two revisions and one re-retrieval in
Cases 1, 2 and 4. They terminated in limitation. Case 2's injected overstatement
was correctly flagged in the Chroma reruns, but no complete corrected answer was
released. Case 4 triggered re-retrieval and recovered candidate evidence, but did
not release a verified answer. All recorded runs met the 180-second ceiling;
normal Case 1 runs in this table exceeded the 60-second target. A separate UI
run released an answer in 58.2 seconds; this does not establish consistent quality.

The follow-up changes balance the evidence packet across represented facets,
preserve valid supported claims, pair each claim with its actual cited passages,
and enforce citation/coverage invariants. These changes do not automatically
approve claims rejected by the model. Case 4's structural check now requires a
recovered citation in the originally missing facet's final claim. Revalidate
with the opt-in reviewer tests and the full real-model evaluation before release.
Recall@3 and the human claim audit are still outstanding.

### Post-Merge Retrieval Evaluation

The integrated FinSight AI prototype was evaluated using 10 questions and 26 research facets.

> Measured before the label review in #28 (draft labels) and on a different machine from the
> [Retrieval](#retrieval) results above, which use the reviewed labels. The rewrites come from the
> model and differ between machines and Ollama sessions, so the rewriting rows are not directly
> comparable.

| Search backend | Without rewriting | With rewriting — Run 1 | With rewriting — Run 2 |
| --- | --- | --- | --- |
| TF-IDF | 0.23 | 0.59 | 0.63 |
| ChromaDB | 0.30 | 0.60 | 0.60 |

Query rewriting improved retrieval recall for both search backends. ChromaDB achieved a consistent Recall@3 of 0.60 across both post-merge runs, while TF-IDF showed variation between 0.59 and 0.63.

ChromaDB remains the default retrieval backend to satisfy the project's embedding-based retrieval requirement. TF-IDF is retained as a comparison baseline.

The NFR-02 target of 0.80 remains unmet. Results are provisional because relevance labels have not yet been independently reviewed. Further improvements to query rewriting, retrieval coverage and relevance filtering are recommended.