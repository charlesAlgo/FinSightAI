# Architecture

**Owner:** Role E · **Source:** design document v2.0, sections 4 and 6

## 1. Layers

The system has five layers. Each layer only calls the layer below it. This keeps the parts independent enough for five people to build them at the same time.

![FinSight AI v2 architecture](images/architecture.png)

*Figure 1. FinSight AI v2 architecture. Arrows show which part calls which.*

| Layer | What it does | Main parts |
| --- | --- | --- |
| Presentation | Takes the analyst's question and shows the answer, citations, limitations and the run trace | Streamlit app |
| Orchestration | Holds the run state, decides which node runs next and enforces loop limits | `ResearchGraph` (LangGraph), `InMemorySaver` |
| Agents | Do the reasoning. Each agent is one graph node with its own prompt | Planner, Retrieval, Writer, Reflection |
| Tools and services | Deterministic search and a single client for all model calls | `ChromaPassageSearch` (embeddings, default) or `PassageSearch` (TF-IDF baseline), `LLMClient` |
| Data and model | Stores the source snapshot and serves the language model | SQLite knowledge base, Ollama with Qwen2.5-7B-Instruct |

**Ingestion** is separate from runs. The ingestion script runs offline, once per snapshot. It captures the FCAC article, splits it into chunks that keep their heading paths, and stores the snapshot URL, title, fetch date and content hash. A run never changes the knowledge base. See [KNOWLEDGE_BASE.md](KNOWLEDGE_BASE.md).

All four agents use the same local model through the same `LLMClient`, each with its own prompt and temperature. Every agent returns JSON, which is checked against a Pydantic schema before it is written into the shared state.

## 2. What changed from version 1

| Area | Version 1 | Version 2 |
| --- | --- | --- |
| Number of agents | 2: Research Agent, Reflection Agent | 4: Planner, Retrieval, Writer, Reflection |
| Orchestration | Plain Python driver with a fixed route | LangGraph `StateGraph` with conditional edges |
| Question analysis | None. Facets were mentioned but never defined | Planner produces a facet list that becomes the reviewer's checklist |
| Out-of-scope questions | Detected only if search returned nothing | Planner flags them before any search |
| Search | Original question sent to TF-IDF, top 3 passages | Queries rewritten per facet in FCAC wording, searched by embeddings (TF-IDF kept as the baseline, ADR-010), then filtered. Up to 8 passages |
| When review fails | Revise once with the same passages | Revise (up to 2 times) or search again for missing facets (once) |
| Maximum model calls | 4 | 12 (hard budget) |
| Shared run data | Held in driver variables | Typed `ResearchState`, kept in LangGraph's in-memory checkpointer |
| Who releases the answer | Python driver only | Release node only (same rule, now a graph node) |

## 3. LangGraph workflow

The workflow is a LangGraph `StateGraph` with six nodes: four agent nodes (`plan`, `retrieve`, `write`, `review`) and two end nodes (`release` and `limitation`). Conditional edges decide what runs next. The dashed edges are the loops that let the graph go back.

![LangGraph state graph](images/workflow.png)

*Figure 2. LangGraph state graph. Dashed orange edges move back to an earlier node.*

### 3.1 Routing rules

Routers are plain Python functions. They read the state and return the name of the next node. They make no model calls, so they are easy to unit-test. **Every row below needs a unit test.**

| From | Condition (checked in this order) | Go to |
| --- | --- | --- |
| any node | `model_calls` has reached `max_model_calls` (12) | `limitation` |
| `plan` | `answerable` is false | `limitation` |
| `plan` | `answerable` is true and there is at least one facet | `retrieve` |
| `retrieve` | no passage with a positive score for any facet | `limitation` |
| `retrieve` | `evidence` is not empty | `write` |
| `write` | always | `review` |
| `review` | `verdict.approved` is true | `release` |
| `review` | a `MISSING_EVIDENCE` issue exists and `retrieval_count < 1` | `retrieve` (missing facets only) |
| `review` | other issues exist and `revision_count < 2` | `write` (with feedback) |
| `review` | limits reached | `limitation` |

### 3.2 End nodes

- **`release`** builds the final response from the approved draft. Each claim carries its chunk ID, heading path, source URL and snapshot date.
- **`limitation`** releases only the claims the reviewer marked as supported, plus a plain statement of what could not be answered and why. The analyst never receives a blank answer or an unchecked claim.

### 3.3 Shared state

All nodes read and write one typed `ResearchState`. A node returns only the fields it changed, and LangGraph merges them. The field types are in [INTERFACES.md](INTERFACES.md).

```python
class ResearchState(TypedDict):
    run_id: str
    question: str
    snapshot_version_id: str
    facets: list[Facet]
    answerable: bool
    scope_note: str
    queries: dict[str, list[str]]      # facet_id -> queries
    evidence: list[Passage]            # max 8
    draft: Draft | None
    verdict: Verdict | None
    revision_count: int                # rewrites after the first draft
    retrieval_count: int               # extra retrieval passes
    model_calls: int
    status: str                        # running | released | limited
    final_response: FinalResponse | None
    trace: list[str]                   # shown in the UI
```

### 3.4 Graph construction

```python
g = StateGraph(ResearchState)
g.add_node("plan", planner.run)
g.add_node("retrieve", retriever.run)
g.add_node("write", writer.run)
g.add_node("review", reflector.run)
g.add_node("release", release_node)
g.add_node("limitation", limitation_node)

g.add_edge(START, "plan")
g.add_conditional_edges("plan", route_after_plan, ["retrieve", "limitation"])
g.add_conditional_edges("retrieve", route_after_retrieve, ["write", "limitation"])
g.add_edge("write", "review")
g.add_conditional_edges("review", route_after_review,
                        ["release", "write", "retrieve", "limitation"])
g.add_edge("release", END)
g.add_edge("limitation", END)

app = g.compile(checkpointer=InMemorySaver())
```

**Safety net.** Also pass a `recursion_limit` (for example 20) when invoking the graph. The routers already cap the loops. The recursion limit catches a routing bug.

### 3.5 Limits

Every limit lives in `Settings` (`finsight/config.py`):

| Setting | Value | Meaning |
| --- | --- | --- |
| `max_revisions` | 2 | Rewrites after the first draft (`review → write`) |
| `max_retrievals` | 1 | Extra retrieval passes (`review → retrieve`) |
| `max_model_calls` | 12 | Hard budget for one run |
| `k` | 3 | Passages returned per search query |
| `max_evidence` | 8 | Passages in the evidence packet |

A normal run uses 5 model calls. The worst case (1 extra retrieval, 2 revisions) uses 11, which stays inside the 12-call budget.

## 4. Repository layout

```
FinSightAI/
  app/streamlit_app.py
  finsight/
    config.py            # Settings: base URL, model name, limits
    models.py            # Facet, Passage, Claim, Draft, Verdict, ...
    state.py             # ResearchState
    graph.py             # build_graph(), routers, release, limitation
    agents/  base.py  planner.py  retrieval.py  writer.py  reflection.py
    prompts/ planner.md  retrieval.md  writer.md  reflection.md
    tools/search.py      # PassageSearch
    llm/client.py        # LLMClient
    kb/ingest.py  kb/store.py
  data/snapshot/         # captured FCAC chunks (JSON) + metadata
  eval/  labels.json  defective_drafts.json  run_eval.py
  notebooks/colab_ollama.ipynb
  tests/                 # one test file per module
  docs/  images/  agents/  ...
  .github/workflows/ci.yml
  .env.example  pyproject.toml  README.md  CONTRIBUTING.md
```

## Integration implementation note

The UI backend supports `SEARCH_BACKEND=chroma` (default) or `SEARCH_BACKEND=tfidf` (baseline).
Both backends are initialized through the centralized `build_search()` factory.
Both use the pinned SQLite snapshot and the existing `search_passages` contract. ChromaDB
is an optional enhancement to the baseline design; selecting it for the final release requires
team agreement and validation. The graph records node names, elapsed time and cumulative model
calls in the existing `ResearchState.trace`. `run()` still returns `FinalResponse`; the app uses
`run_detailed()` to obtain the trace separately, so no frozen schema changes are required.
