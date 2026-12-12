# Architecture Decision Records

**Owner:** each decision's owner (role shown in each ADR) · **Source:** design document v2.0, section 10

Each record is a decision the team must be able to defend. The status is **Proposed** until the design is approved at M0. It then becomes **Accepted**. To change a decision later, add a new ADR that supersedes the old one, and do not edit history. Open a `docs/` pull request for it.

Template for new records:

```markdown
## ADR-0NN: <decision>
- Status: Proposed | Accepted | Superseded by ADR-0NN
- Owner: <Name> (Role <X>)
- Date: YYYY-MM-DD
### Context
### Decision
### Consequences (what we gain / what it costs / how we limit the cost)
```

---

## ADR-001: Four agents instead of two

- **Status:** Proposed · **Owner:** Amaru Livermore (Role E) · **Date:** 2026-12-09
- **Context:** Version 1 used a single Banking Research Agent to search, draft and revise, plus a Reflection Agent. Facets were mentioned but never defined, so the reviewer had no checklist.
- **Decision:** Split the work across Planner, Retrieval, Writer and Reflection agents.
- **Gain:** One clear job per agent; a facet checklist; query rewriting.
- **Cost:** More model calls, more prompts to tune, slower runs.
- **Limiting the cost:** Short JSON outputs; a hard 12-call budget.

## ADR-002: LangGraph instead of a plain Python driver

- **Status:** Proposed · **Owner:** Amaru Livermore (Role E) · **Date:** 2026-12-09
- **Context:** Version 1's fixed route could not loop back to earlier steps.
- **Decision:** Run the agents as nodes in a LangGraph `StateGraph` with conditional edges.
- **Gain:** Loops become edges; typed state; the graph is easy to draw and test.
- **Cost:** A new framework to learn in three days; one more dependency.
- **Limiting the cost:** A small graph (6 nodes); one owner; routers are plain, testable functions.

## ADR-003: Loop back to retrieval

- **Status:** Proposed · **Owner:** Amaru Livermore (Role E, with Charles Role B and Rananjay Role D) · **Date:** 2026-12-09
- **Context:** Version 1 could only rewrite with the same three passages, so it could not recover a passage the first search missed.
- **Decision:** When the reviewer reports `MISSING_EVIDENCE`, return to Retrieval for the missing facets only.
- **Gain:** Recovers passages that the first search missed.
- **Cost:** Risk of loops and less predictable runs.
- **Limiting the cost:** At most 1 extra retrieval and 2 revisions. Every run ends in release or limitation.

## ADR-004: TF-IDF plus query rewriting, no embeddings

- **Status:** Proposed · **Owner:** Charles Shalua (Role B) · **Date:** 2026-12-09
- **Decision:** Keep scikit-learn TF-IDF with cosine similarity. Add per-facet query rewriting in FCAC wording.
- **Gain:** Reproducible, fast, no second model.
- **Cost:** Rewrite quality depends on a 7B model.
- **Limiting the cost:** Measure Recall@3 with and without rewriting. Embeddings are listed as future work.

## ADR-005: One local model for all agents

- **Status:** Proposed · **Owner:** Nicholas Gacia (Role C, with Rananjay Role D) · **Date:** 2026-12-09
- **Decision:** All four agents use Qwen2.5-7B-Instruct (4-bit) through one Ollama server and one `LLMClient`.
- **Gain:** One install, low memory, and enquiries stay on the machine.
- **Cost:** Shared blind spots: the reviewer may agree with the writer's mistakes.
- **Limiting the cost:** Different prompts and temperature 0 for review; seeded defective drafts; a human audit of held-out answers.

## ADR-006: JSON outputs checked by Pydantic

- **Status:** Proposed · **Owner:** Nicholas Gacia (Role C) · **Date:** 2026-12-09
- **Decision:** Every agent returns JSON, which is validated against a Pydantic v2 schema before it enters the state.
- **Gain:** Routers stay simple and reliable.
- **Cost:** 7B models sometimes break JSON.
- **Limiting the cost:** Ollama JSON mode; one repair retry; then a limitation.

## ADR-007: Evidence capped at 8 passages

- **Status:** Proposed · **Owner:** Charles Shalua (Role B) · **Date:** 2026-12-09
- **Decision:** The evidence packet holds at most 8 passages, each tagged with its facet.
- **Gain:** The reviewer's context stays small and checkable.
- **Cost:** Broad questions may lose some evidence.
- **Limiting the cost:** Gaps are reported, never hidden.

## ADR-008: One pinned FCAC snapshot

- **Status:** Proposed · **Owner:** Rostom Lamadrid (Role A) · **Date:** 2026-12-09
- **Decision:** The only source is one dated snapshot of the FCAC article "Chequing accounts".
- **Gain:** Stable citations; easy to inspect.
- **Cost:** Narrow coverage; no current prices.
- **Limiting the cost:** The Planner flags out-of-scope questions before search.

## ADR-009: State kept in memory only

- **Status:** Proposed · **Owner:** Amaru Livermore (Role E) · **Date:** 2026-12-09
- **Decision:** Run state lives in LangGraph's `InMemorySaver`. Nothing about a run is written to disk.
- **Gain:** Analyst questions are not stored (NFR-06).
- **Cost:** No history between sessions; a crash loses the run.
- **Limiting the cost:** Acceptable for a prototype.
