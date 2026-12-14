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

- `eval/labels.json`: for each answerable test question, the facets and the chunk IDs that are relevant to each facet. Draft it at M1, **before** running the system, so the labels are not shaped by its output.
- `eval/defective_drafts.json`: 10 drafts with known defects (uncited, unsupported, overstated, missing evidence), used to measure reviewer false approvals.

## 3. Running the evaluation

```bash
python eval/run_eval.py
```

_Role B: document the command-line options and output format once `run_eval.py` is merged._

The full evaluation runs on the GPU laptop. Colab is only a backup.

## 4. Results

_Recorded on Sunday 13 December 2026, against tag `v2.0-rc`._

### Retrieval

| Setting | Average Recall@3 | Notes |
| --- | --- | --- |
| Without query rewriting (v1 baseline) | _TBD_ | |
| With query rewriting | _TBD_ | |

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
| 1. Compare fee structures | | | | |
| 2. Overstated claim | | | | |
| 3. Missing price | | | | |
| 4. Missing evidence | | | | |
| 5. Out of scope | | | | |

### Human audit

_Role D and one other member: list each held-out answer, claim by claim, with supported / not supported._

## Part E verification update

`eval/labels.json` is a draft set selected from the pinned article, before measuring retrieval.
Role B must confirm relevance and coverage. The initial TF-IDF, no-rewrite baseline measured
**0.1333 (13.33%)** across five labelled facets using the supplied snapshot. This is a preliminary
measurement, not a final NFR pass. Some facets have more than three relevant labels; their
maximum achievable Recall@3 is `3 / number of relevant labels`, so the team must review the
metric/target and annotation protocol rather than remove relevant labels to inflate recall.

Run from the repository root (with dependencies installed):

```bash
python -m eval.run_eval --baseline-only --output eval/baseline-local.json
python -m eval.run_eval --backend both --output eval/retrieval-local.json
python -m eval.run_cases --backend tfidf --output eval/cases-local.json
```

Rewritten retrieval pools each facet's query results by best similarity, keeps three unique
chunk IDs and measures intersection with all relevant labelled IDs. Both engines use the
same real-model rewrites. The case runner uses the real graph and deliberately injects a
bad claim in Case 2 and masks first-pass evidence in Case 4. It saves synthetic test-only
node updates, evidence, draft, verdict, route, call counts and latency. Structural pass is
not a substitute for human review of claim support and facet coverage. No real-model results
have been recorded by this update. See [verification guide](PART_E_VERIFICATION.md).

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
