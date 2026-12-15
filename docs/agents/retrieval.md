# Retrieval Agent

**Owner:** Role B · **Code:** `finsight/agents/retrieval.py`, `finsight/tools/chroma_search.py`, `finsight/tools/search.py`, `finsight/tools/__init__.py` · **Prompt:** `finsight/prompts/retrieval.md` · **Source:** design document v2.0, section 5.2

## Job

The Retrieval Agent turns each facet into **1 or 2 search queries in FCAC wording**. It calls the search tool and drops passages that matched on words but are off topic.

| Item | Detail |
| --- | --- |
| Reads | `facets`; on a second pass, also `verdict.missing_facets` |
| Writes | `queries`, `evidence` (up to 8 passages, each tagged with its facet), `retrieval_count` (and `model_calls`) |
| Model calls | 2: one to rewrite queries, one to judge relevance |
| Interface | `IRetrieve`: `run(state) -> {queries, evidence, retrieval_count, model_calls}` |

## Search tool

`search_passages(query, k=3) -> list[Passage]` (interface `ISearch`, typed as `SearchBackend`). `Settings.search_backend`, read from `SEARCH_BACKEND`, picks the class through `build_search()` (ADR-010):

| | `ChromaPassageSearch` (`chroma`, default) | `PassageSearch` (`tfidf`, baseline) |
| --- | --- | --- |
| Index | all-MiniLM-L6-v2 embeddings (ONNX, CPU) in an in-memory ChromaDB collection | scikit-learn `TfidfVectorizer` fitted on the chunks |
| Ranking | cosine similarity over **every** chunk, so it is exact, not approximate | cosine similarity |
| Setup | `python -m finsight.tools.chroma_search --download`, once | none |

Both classes:

- return **positive scores only**, rounded to 6 decimals;
- **break ties by chunk ID**, so the same query always returns the same passages (NFR-07);
- rebuild the index with `rebuild(version_id)` when the snapshot changes.

The search is deterministic. Only the query rewriting and the relevance filter use the language model.

**Privacy (NFR-06).** The embedding model is read from disk only. If it was not downloaded at setup, `ChromaPassageSearch` raises `EmbeddingModelMissing` and never downloads it during a run. Chroma telemetry is off. Queries are embedded in-process, so they never leave the machine.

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
| Search ranking, positive-score filter and tie-break by chunk ID (both backends) | Unit |
| Embedding ranking matches brute-force cosine similarity; two indexes give identical results | Unit (`tests/test_chroma_search.py`) |
| Missing embedding model raises `EmbeddingModelMissing` and does not download | Unit |
| Query rewrite and relevance filter with a `FakeLLM` | Unit |
| Evidence cap of 8 and facet tagging | Unit |
| Second pass searches only missing facets and appends | Unit |
| Recall@3 with and without query rewriting | Evaluation (see [EVALUATION.md](../EVALUATION.md)) |
| Case 4: re-retrieval recovers the removed passage | Integration (with Role E) |

## Cut-list note

If the team falls behind, the **first** item on the cut list drops the relevance-filter call and keeps only query rewriting. That saves one call per pass. See [ROADMAP.md](../ROADMAP.md#cut-list).

## Notes

### Measured Recall@3 (13 December 2026, reviewed labels)

| | TF-IDF | Embeddings |
| --- | --- | --- |
| Without rewriting | 0.21 | 0.28 |
| With rewriting | 0.49 | 0.59 |

Neither reaches the NFR-02 target of 0.80. The details and method are in [EVALUATION.md](../EVALUATION.md#retrieval). `RetrievalAgent.rewrite_queries` is a separate static method so the evaluation calls exactly the prompt the agent uses.

### Known weakness: list items lose their heading

The snapshot stores each list item as its own chunk, without the sentence that introduces the list. For example, "To reduce ATM withdrawal fees:" is chunk 0066, and its tips ("think about how much cash you need to carry", "use your debit card in stores …") are chunks 0067 to 0069. A query about ATM fees matches the heading but not the tips, so the evidence can hold the heading alone, which supports no claim. This is why Q07 released no answer on 15 December 2026 after the Planner started giving it a single facet. A fix would index each list item together with its list heading, while still citing the item's own chunk. That changes Recall@3, so it needs a new eval run.
