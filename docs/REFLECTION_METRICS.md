# Reflection metrics

This document covers the reflective (introspection) capability required by the COMP 248 design deliverable. It defines the metrics, justifies each one, and describes the offline workflow that produces them.

The implementation lives in `finsight/reflection_metrics.py`; the tests are in `tests/test_reflection_metrics.py`. The Reflection Agent itself remains in `finsight/agents/reflection.py`.

> **Scope note:** the metrics are an evaluation utility. They are computed from `Draft`, `Verdict`, and `Facet` objects after a run, in a script or test. They are not currently invoked by `run_research_detailed()` and are not displayed in the Streamlit trace. Treat the numbers as offline measurements, not live production telemetry.

## Why measure reflection at all

The Reflection Agent already blocks unsupported claims. Without metrics, though, the team cannot show whether that check is working, whether revisions improve an answer, or whether the system is becoming more reliable over time. A reviewer that always says "approved" and one that always says "rejected" would look identical in the UI. Metrics make the difference visible and give the report evidence for the quality rubric.

## Metrics

| Metric | Definition | Why it is used |
| --- | --- | --- |
| Claim support rate | Supported claims divided by written claims | Directly measures how much of the answer survived verification; the core promise of the system is that every claim is cited and checked |
| Facet coverage | Answerable facets with at least one supported claim, divided by all answerable facets | Catches a technically correct answer that silently ignores part of the question |
| Unresolved issues | Count of review issues still open at the end of the run | Distinguishes "released with no problems" from "released after problems were fixed" |
| Issue mix | Counts by `UNCITED`, `UNSUPPORTED`, `OVERSTATED`, `MISSING_EVIDENCE` | Shows which failure mode dominates, so the team knows whether to improve prompting, retrieval, or the writer |
| Revision yield | Revisions used before release, plus the first-pass release rate | Tests whether the loop adds value or just adds latency and model calls |
| Release readiness | Approved, no issues, all claims supported, all facets covered | One boolean that mirrors the graph's release gate, useful in dashboards and tests |

These are diagnostic and process metrics, not a substitute for human judgement of answer quality. They are deliberately cheap: all of them are computed from objects that already exist, so evaluation adds no model calls and no latency.

### Formulas

- Claim support rate = supported claims / written claims
- Facet coverage = covered answerable facets / answerable facets
- First-pass release rate = runs released with zero revisions / total runs
- Mean revisions = total revisions / total runs

Rates are rounded to four decimal places. An empty run or an empty batch returns `0.0` rather than raising, so a failed run cannot crash a report.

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
2. The Reflection Agent reviews every claim against its cited passage and returns a `Verdict`.
3. `validate_review()` enforces structural invariants: citations must point to available passages, claim IDs must be unique, and every planned facet must be covered.
4. In an evaluation script or test, `compute_reflection_metrics()` is called with the run's `Draft`, `Verdict`, and `Facet` objects and records the outcome of that pass. The production graph does not call it.
5. If the verdict is not release-ready, the graph routes back to the Writer or Retrieval; `revisions_used` is passed into the next metrics record.
6. The run ends in a release or a limitation. `aggregate_reflection_metrics()` rolls the records up for the evaluation report. Aggregation is done over saved records, not inside the live request path.

## Runtime status and path to integration

Current state:

- The module is importable and unit-tested, but no production call site exists.
- `run_research_detailed()` does not construct or emit metrics records.
- The Streamlit trace shows Reflection Agent verdicts and issues, but not these computed rates.
- Any figures quoted in the report must therefore come from an explicit evaluation run, with the run count stated.

To make the metrics live later, three changes are needed:

1. Build a metrics record inside `run_research_detailed()` immediately after `validate_review()` returns.
2. Attach the record to the returned result object and accumulate it in a run-level list.
3. Render the per-run figures in the Streamlit trace, and persist records for aggregate reporting.

Until those changes land, describe this as an offline evaluation layer in the report and demo.

## Worked example (illustrative)

The numbers below are fabricated to show how the formulas apply. They are not measured results and must not be quoted as findings.

Suppose a run produces four cited claims across three answerable facets, and the reviewer returns this verdict:

- Four claims written: `c1`, `c2`, `c3`, `c4`.
- Supported claims: `c1`, `c2`, `c3`. Claim `c4` is marked `OVERSTATED`.
- Facets covered by supported claims: two of three; the third facet had only `c4` behind it.
- Revisions used before the run ended: one.
- Final verdict: not release-ready, because one issue remains open.

Computation:

- Claim support rate = 3 / 4 = `0.75`
- Facet coverage = 2 / 3 = `0.6667`
- Unresolved issues = 1 (`OVERSTATED`)
- Release readiness = false

Interpretation: the answer is mostly grounded but overstates one claim, and that same claim was the only support for a facet. The likely fix is Writer prompting plus targeted retrieval for the uncovered facet, not a wholesale rewrite. If this pattern repeats across runs, the issue mix will show `OVERSTATED` dominating, which points at the Writer.

Aggregate view: if ten such runs were recorded and only two released on the first pass, the first-pass release rate would be 2 / 10 = `0.20`, with a mean of however many revisions the ten runs used in total divided by ten.

## Evaluation protocol

A small, fixed protocol is enough to produce defensible numbers:

1. Choose a fixed suite of eight questions that exercise different facet counts and evidence availability. Keep the same suite for every comparison.
2. Run each question once through the normal pipeline, saving the final `Draft`, `Verdict`, and `Facet` objects.
3. Compute per-run metrics from those saved objects using `compute_reflection_metrics()`.
4. Record the run count and the per-run table, then call `aggregate_reflection_metrics()` for the summary.
5. Manually spot-check roughly 20 percent of supported claims against their cited passages. Report how many spot-checks disagreed with the reviewer.
6. Report first-pass release rate with the sample size, for example "2 of 8 first-pass releases," not just a percentage.

This protocol is deliberately modest. Eight runs will not support strong statistical claims, but they will show whether the reflection loop changes outcomes and where it fails.

## Interpretation guide

- A high support rate with low facet coverage means the system writes safe but incomplete answers. The fix is usually retrieval, not the reviewer.
- A low support rate with many `OVERSTATED` issues points at the Writer's prompting: it is generalising beyond the source.
- Many `MISSING_EVIDENCE` issues point at chunking or query rewriting in the Retrieval Agent.
- A first-pass release rate near zero with a high mean revision count means the loop is doing real work, but also that the first draft is weak. Report both, and the cost in model calls from `docs/COST.md`.
- Metrics are reported per run and in aggregate. Aggregate numbers should always state the number of runs they are based on.

## Mapping to the deliverable

| Deliverable requirement | Where it is addressed |
| --- | --- |
| Reflective capability (introspection) | Reflection Agent plus this evaluation metrics layer |
| Metric(s) used | Claim support rate, facet coverage, unresolved issues, issue mix, revision yield |
| Justification | "Why it is used" column above; metrics tie directly to the citation guarantee |
| Workflow | Diagram and numbered steps above |
| Prototype demonstration of the reflective agent | Streamlit run trace shows the Reflection Agent's verdict and issue handling; per-run metric figures come from a separate evaluation run |

## Limitations

- The metrics trust the reviewer's `supported_claim_ids`. If the model approves a claim it did not actually check, the support rate is optimistic. `validate_review()` reduces this risk but cannot eliminate it.
- Coverage counts facets, not the quality of the claims that cover them.
- Small evaluation batches make the first-pass release rate noisy; report the sample size alongside it.
- Because the layer is offline, it measures what a run produced when evaluated, not what every live request produces.
- Records must be generated deliberately; a normal user session does not create metrics output.
