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

- `eval/labels.json`: for each answerable test question, the facets and the chunk IDs that are relevant to each facet. Draft it at M1, **before** running the system, so the labels are not shaped by its output. The current file has 10 questions (Case 1 included) and 26 facets, labelled from `data/snapshot/chunks.json` before any search was run. Its `status` field stays `draft` until Role B has checked every facet, and `run_eval.py` marks results as provisional until then.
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

Run on 13 December 2026 with `python eval/run_eval.py`, Qwen2.5-7B-Instruct through Ollama, 10 questions and 26 facets. The labels are still `draft`, so these numbers are provisional until Role B reviews `eval/labels.json`. Three runs gave identical results for every facet.

| Setting | TF-IDF (baseline) | Embeddings (ChromaDB, default) | Notes |
| --- | --- | --- | --- |
| Without query rewriting (v1 baseline) | 0.23 | 0.30 | One query, the original question, top 3, shared by all of the question's facets |
| With query rewriting | 0.52 | **0.61** | Union of each rewritten query's top 3, per facet |

Target (NFR-02): an average of 0.80 or higher. **Not met by either backend.** Query rewriting roughly doubles recall for both backends, and embeddings beat TF-IDF on average in both settings. Embeddings are not better on every facet: with rewriting they score 0 on Q02 F2, Q02 F3 and Q03 F3, which TF-IDF finds. Both backends score 0 on Q10 F2 and F3, and at most 0.25 on Q01 F2, even with rewriting. Run `python eval/run_eval.py` for the breakdown per facet.

### Answer quality

| Metric | Result | Target met? |
| --- | --- | --- |
| Groundedness | _TBD_ | |
| Facet coverage | _TBD_ | |
| Reviewer false approvals | _TBD_ / 10 | |
| Loop recovery | _TBD_ | |

### Test cases

| Case | Route taken | Model calls | Time (s) | Pass? |
| --- | --- | --- | --- | --- |
| 1. Compare fee structures | plan → retrieve → (write → review) ×3 → limitation | 9 | 70 to 73 | **No** with the old Planner prompt: 7 of 8 runs ended in a limitation that released no claim. **With the Planner prompt fix, 2 of 2 runs were released** after the first review: plan → retrieve → write → review → release, 5 calls, 39 to 42 s |
| 2. Overstated claim | | | | |
| 3. Missing price | | | | |
| 4. Missing evidence | | | | |
| 5. Out of scope | plan → limitation | 1 | 4 | **Yes.** The scope note says investment recommendations are out of scope. No search was run. Same result in 2 runs |

Cases 1 and 5 ran on 13 December 2026 with Qwen2.5-7B-Instruct through Ollama, on an RTX 4070 Ti SUPER, with the default embedding search.

**Why Case 1 fails.** The Planner finds the three designed facets. In the first evidence packet, 5 of the 8 passages are for F3, the excess charges. The 2 passages for F1, the transaction volume (chunks 0112 and 0119), are not among the F1 chunks labelled relevant in `eval/labels.json`. The reviewer marks every claim `UNSUPPORTED` or `UNCITED`, including a claim that does cite chunk 0102. It lists F1 under `missing_facets` and approves no claim. No issue has the type `MISSING_EVIDENCE`, so the router never sends the run back to Retrieval: it revises twice, stops at the revision limit and releases nothing. In the one released run, the claims only restated the facets ("... should be compared") and did not say what the article says. Most of the causes lie in the reviewer and the router (Roles D and E). Retrieval (Role B) and Writer (Role C) contribute too. After the Planner prompt fix, the facets are worded differently, and both runs so far were released. That is too few runs to call the problem fixed: the reviewer and router issues above still apply.

### Human audit

_Role D and one other member: list each held-out answer, claim by claim, with supported / not supported._
