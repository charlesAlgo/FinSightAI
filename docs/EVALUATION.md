# Evaluation

**Owner:** Charles Shalua (Role B, with Rananjay, Role D) · **Code:** `eval/run_eval.py`, `eval/labels.json`, `eval/defective_drafts.json` · **Source:** design document v2.0, section 16.3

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

_Charles (Role B): document the command-line options and output format once `run_eval.py` is merged._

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

_Rananjay (Role D) and one other member: list each held-out answer, claim by claim, with supported / not supported._
