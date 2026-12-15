# Reflection metrics

This document covers the reflective (introspection) capability required by the
COMP 248 design deliverable. It defines the metrics, justifies each one, and
describes the workflow that produces them.

The implementation lives in `finsight/reflection_metrics.py`; the tests are in
`tests/test_reflection_metrics.py`. The Reflection Agent itself remains in
`finsight/agents/reflection.py`.

## Why measure reflection at all

The Reflection Agent already blocks unsupported claims. Without metrics,
though, the team cannot show whether that check is working, whether revisions
improve an answer, or whether the system is becoming more reliable over time.
A reviewer that always says "approved" and one that always says "rejected"
would look identical in the UI. Metrics make the difference visible and give
the report evidence for the quality rubric.

## Metrics

| Metric | Definition | Why it is used |
| --- | --- | --- |
| Claim support rate | Supported claims divided by written claims | Directly measures how much of the answer survived verification; the core promise of the system is that every claim is cited and checked |
| Facet coverage | Answerable facets with at least one supported claim, divided by all answerable facets | Catches a technically correct answer that silently ignores part of the question |
| Unresolved issues | Count of review issues still open at the end of the run | Distinguishes "released with no problems" from "released after problems were fixed" |
| Issue mix | Counts by `UNCITED`, `UNSUPPORTED`, `OVERSTATED`, `MISSING_EVIDENCE` | Shows which failure mode dominates, so the team knows whether to improve prompting, retrieval, or the writer |
| Revision yield | Revisions used before release, plus the first-pass release rate | Tests whether the loop adds value or just adds latency and model calls |
| Release readiness | Approved, no issues, all claims supported, all facets covered | One boolean that mirrors the graph's release gate, useful in dashboards and tests |

These are diagnostic and process metrics, not a substitute for a human
judgement of answer quality. They are deliberately cheap: all of them are
computed from the `Draft`, `Verdict` and `Facet` objects that already exist,
so introspection adds no model calls and no latency.

### Formulas

- Claim support rate = supported claims / written claims
- Facet coverage = covered answerable facets / answerable facets
- First-pass release rate = runs released with zero revisions / total runs
- Mean revisions = total revisions / total runs

Rates are rounded to four decimal places. An empty run or an empty batch
returns `0.0` rather than raising, so a failed run cannot crash a report.

## Workflow

```
Planner -> Retrieval -> Writer -> Reflection
                                     |
                          validate_review()
                                     |
                    +----------------+----------------+
                    |                                 |
             release_ready                     issues found
                    |                                 |
             FinalResponse                  Writer (max 2 revisions)
                                                      |
                                              Retrieval (once, if evidence missing)
                                                      |
                                              Reflection again
```

1. The Writer produces a `Draft` of cited claims.
2. The Reflection Agent reviews every claim against its cited passage and
   returns a `Verdict`. A claim verified in the previous review stays verified
   (see [agents/reflection.md](agents/reflection.md)).
3. `validate_review()` enforces structural invariants: citations must point to
   available passages, claim IDs must be unique, and every planned facet must
   be covered.
4. If the verdict is not release-ready, the graph routes back to the Writer or
   Retrieval.
5. The run ends in a release or a limitation.
6. `python -m eval.run_cases --backend chroma --output eval/cases-local.json`
   calls `compute_reflection_metrics()` on each case's final draft, verdict and
   facets, with the run's revision count, and stores the result as
   `reflection_metrics`. It then stores `aggregate_reflection_metrics()` over
   all cases as `reflection_summary` and prints both. The app does not compute
   them.

A question the Planner correctly refuses (Cases 3 and 5) has no claims, so it
counts as not released: it lowers the first-pass release rate even though the
refusal is the right outcome. Read that rate over answerable questions only.

## Interpretation guide

- A high support rate with low facet coverage means the system writes safe but
  incomplete answers. The fix is usually retrieval, not the reviewer.
- A low support rate with many `OVERSTATED` issues points at the Writer's
  prompting: it is generalising beyond the source.
- Many `MISSING_EVIDENCE` issues point at chunking or query rewriting in the
  Retrieval Agent.
- A first-pass release rate near zero with a high mean revision count means
  the loop is doing real work, but also that the first draft is weak. Report
  both, and the cost in model calls from `docs/COST.md`.
- Metrics are reported per run and in aggregate. Aggregate numbers should
  always state the number of runs they are based on.

## Mapping to the deliverable

| Deliverable requirement | Where it is addressed |
| --- | --- |
| Reflective capability (introspection) | Reflection Agent plus this metrics layer |
| Metric(s) used | Claim support rate, facet coverage, unresolved issues, issue mix, revision yield |
| Justification | "Why it is used" column above; metrics tie directly to the citation guarantee |
| Workflow | Diagram and numbered steps above |
| Prototype demonstration of the reflective agent | Streamlit run trace plus these per-run figures |

## Limitations

- The metrics trust the reviewer's `supported_claim_ids`. If the model
  approves a claim it did not actually check, the support rate is optimistic.
  `validate_review()` reduces this risk but cannot eliminate it.
- Coverage counts facets, not the quality of the claims that cover them.
- Small evaluation batches make the first-pass release rate noisy; report the
  sample size alongside it.
