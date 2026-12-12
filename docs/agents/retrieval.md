# Retrieval Agent

**Owner:** Charles Shalua (Role B) · **Code:** `finsight/agents/retrieval.py`, `finsight/tools/search.py` · **Prompt:** `finsight/prompts/retrieval.md` · **Source:** design document v2.0, section 5.2

## Job

The Retrieval Agent turns each facet into **1 or 2 search queries in FCAC wording**. It calls the search tool and drops passages that matched on words but are off topic.

| Item | Detail |
| --- | --- |
| Reads | `facets`; on a second pass, also `verdict.missing_facets` |
| Writes | `queries`, `evidence` (up to 8 passages, each tagged with its facet), `retrieval_count` (and `model_calls`) |
| Model calls | 2: one to rewrite queries, one to judge relevance |
| Interface | `IRetrieve`: `run(state) -> {queries, evidence, retrieval_count, model_calls}` |

## Search tool

`search_passages(query, k=3) -> list[Passage]` (interface `ISearch`, class `PassageSearch`):

- scikit-learn `TfidfVectorizer`, fitted on the active snapshot's chunks;
- cosine similarity ranking;
- **positive scores only**;
- **ties broken by chunk ID**, so the same query always returns the same passages (NFR-07);
- `rebuild(version_id)` refits the index when the snapshot changes.

The tool is deterministic. Only the query rewriting and the relevance filter use the model.

## Evidence packet

- At most **8 passages** (`Settings.max_evidence`). This keeps the reviewer's context small and checkable.
- Each `Passage` is tagged with the `facet_id` it was found for.
- If no facet has a passage with a positive score, the router sends the run to `limitation`.

## Second pass (re-retrieval loop)

When the reviewer reports `MISSING_EVIDENCE` and `retrieval_count < 1`, the graph returns here. The second pass:

- searches **only the facets in `verdict.missing_facets`**;
- **adds** new passages to the existing packet (it does not replace it);
- increments `retrieval_count`.

## Tests

| Test | Type |
| --- | --- |
| Search ranking, positive-score filter and tie-break by chunk ID | Unit |
| Query rewrite and relevance filter with a `FakeLLM` | Unit |
| Evidence cap of 8 and facet tagging | Unit |
| Second pass searches only missing facets and appends | Unit |
| Recall@3 with and without query rewriting | Evaluation (see [EVALUATION.md](../EVALUATION.md)) |
| Case 4: re-retrieval recovers the removed passage | Integration (with Amaru, Role E) |

## Cut-list note

If the team falls behind, the **first** item on the cut list drops the relevance-filter call and keeps only query rewriting. That saves one call per pass. See [ROADMAP.md](../ROADMAP.md#cut-list).

## Notes

_Charles (Role B): add query-rewrite prompt notes and measured Recall@3 here._
