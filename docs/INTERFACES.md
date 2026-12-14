# Interfaces and classes

**Owner:** Role E · **Source:** design document v2.0, sections 7 and 8

> **Freeze rule.** The interfaces on this page and the schemas in `finsight/models.py` and `finsight/state.py` are **frozen at the end of Milestone 1** (Thursday 10 December). Any later change needs a pull request labelled `interface-change`, approved by the integration lead (Role E) **and** by every owner who uses that interface. See [CONTRIBUTING.md](../CONTRIBUTING.md#special-pull-requests).

## 1. Components

Each component provides an interface (the circle) and uses other components only through their interfaces (the dashed arrows). Owners build against these contracts, so stubs can stand in for unfinished parts from day one.

![UML component diagram](images/component.png)

*Figure 3. UML component diagram. A circle is a provided interface. A dashed arrow means "uses".*

## 2. Interface contracts

| Interface | Provided by | Used by | Contract |
| --- | --- | --- | --- |
| `IResearch` | `ResearchGraph` | Streamlit UI | `run(question: str) -> FinalResponse` |
| `IPlan` | `PlannerAgent` | `ResearchGraph` | `run(state) -> {facets, answerable, scope_note, model_calls}` |
| `IRetrieve` | `RetrievalAgent` | `ResearchGraph` | `run(state) -> {queries, evidence, retrieval_count, model_calls}` |
| `IDraft` | `WriterAgent` | `ResearchGraph` | `run(state) -> {draft, revision_count, model_calls}` |
| `IReview` | `ReflectionAgent` | `ResearchGraph` | `run(state) -> {verdict, model_calls}` |
| `ISearch` | `ChromaPassageSearch` (default), `PassageSearch` (TF-IDF baseline) | `RetrievalAgent` | `search_passages(query, k=3) -> list[Passage]`. Positive scores only, ties broken by chunk ID. Typed as `SearchBackend` in `finsight/tools/__init__.py`; `build_search(store, Settings.search_backend)` picks the class (ADR-010) |
| `IModel` | `LLMClient` | All four agents | `complete_json(system, user, schema) -> Pydantic object`. One repair retry on invalid JSON |
| `IRead` | `KnowledgeStore` | `ChromaPassageSearch`, `PassageSearch` | `active_version() -> SourceVersion`; `chunks(version_id) -> list[Chunk]` |
| `IWrite` | `KnowledgeStore` | Ingestion script | `save_snapshot(version, chunks) -> None` |
| `IChat` | Ollama server | `LLMClient` | `POST /v1/chat/completions` (OpenAI-compatible) |

### Rules that every agent `run(state)` follows

- It returns **only the fields it changed**, as a `dict`. LangGraph merges them into the state.
- It **adds its model calls** to `model_calls` (it returns the new total).
- It validates the model output through `LLMClient.complete_json` before writing it to the state. If the output is still invalid after one repair retry, the run ends in a limitation (NFR-09).

## 3. Domain and state model

These are the data classes every role shares. They live in `finsight/models.py` (Pydantic v2 models) and `finsight/state.py` (`ResearchState` as a `TypedDict`).

![Domain and state classes](images/class_domain.png)

*Figure 4. Domain and state classes. Filled diamonds show that `ResearchState` owns its parts.*

| Class | Fields | Notes |
| --- | --- | --- |
| `SourceVersion` | `version_id: str`, `url: str`, `title: str`, `fetched_at: datetime`, `content_hash: str`, `active: bool` | One captured FCAC snapshot. Owns 1..* `Chunk` |
| `Chunk` | `chunk_id: str`, `version_id: str`, `heading: str`, `position: int`, `text: str` | A stored passage of the snapshot |
| `Facet` | `facet_id: str`, `description: str`, `answerable: bool` | One part of the question. The plan has 1 to 4 facets |
| `Passage` | `chunk_id: str`, `version_id: str`, `heading_path: str`, `position: int`, `text: str`, `score: float`, `facet_id: str` | A copy of a stored `Chunk`, plus its search score and the facet it was found for |
| `Claim` | `claim_id: str`, `facet_id: str`, `text: str`, `chunk_ids: list[str]` | Cites passages by chunk ID. The reviewer checks each claim against those passages |
| `Draft` | `claims: list[Claim]`, `gaps: list[str]`; method `answer_text() -> str` | Has 1..* claims. Facets without evidence appear in `gaps` |
| `IssueType` (enum) | `UNCITED`, `UNSUPPORTED`, `OVERSTATED`, `MISSING_EVIDENCE` | |
| `ReviewIssue` | `claim_id: str`, `issue_type: IssueType`, `feedback: str` | |
| `Verdict` | `approved: bool`, `issues: list[ReviewIssue]`, `missing_facets: list[str]`, `supported_claim_ids: list[str]` | The router reads `missing_facets` to decide whether to search again |
| `Citation` | `chunk_id: str`, `heading_path: str`, `source_url: str`, `snapshot_date: date` | Shown next to each released claim (NFR-08) |
| `FinalResponse` | `status: str`, `answer_text: str`, `citations: list[Citation]`, `limitations: list[str]` | Built only by the `release` and `limitation` nodes |
| `ResearchState` | see [ARCHITECTURE.md §3.3](ARCHITECTURE.md#33-shared-state) | Owns facets, evidence, draft (0..1), verdict (0..1), final response (0..1) |

## 4. Agents and services

All agents inherit from one abstract `BaseAgent`, so the graph treats them the same way. `Settings` holds every limit in one place.

![Agent and service classes](images/class_agents.png)

*Figure 5. Agent and service classes. Hollow triangles show inheritance from `BaseAgent`.*

| Class | Attributes | Methods |
| --- | --- | --- |
| `Settings` | `llm_base_url: str`, `model_name: str`, `max_revisions = 2`, `max_retrievals = 1`, `max_model_calls = 12`, `k = 3`, `max_evidence = 8`, `search_backend = $SEARCH_BACKEND or "chroma"` | — |
| `StreamlitApp` | — | `render() -> None` |
| `ResearchGraph` | `settings: Settings` | `build() -> CompiledGraph`, `run(question) -> FinalResponse`, `route_after_plan(state) -> str`, `route_after_retrieve(state) -> str`, `route_after_review(state) -> str`, `release_node(state) -> dict`, `limitation_node(state) -> dict` |
| `BaseAgent` (abstract) | `#llm: LLMClient`, `#prompt_template: str` | `run(state) -> dict`, `#render_prompt(state) -> str` |
| `PlannerAgent` | — | `run(state) -> dict`, `-classify_scope(question) -> bool` |
| `RetrievalAgent` | `-search: SearchBackend` | `run(state) -> dict`, `rewrite_queries(client, question, facets) -> QueryRewrite` (static; also used by `eval/run_eval.py`), `-filter_relevant(passages) -> list` |
| `WriterAgent` | — | `run(state) -> dict`, `-build_feedback(verdict) -> str` |
| `ReflectionAgent` | — | `run(state) -> dict`, `-check_claims(draft, evidence) -> list`, `-check_coverage(facets, draft) -> list` |
| `LLMClient` | `base_url: str`, `model: str`, `temperature: float` | `complete_json(system, user, schema) -> dict`, `-repair_json(raw, schema) -> dict` |
| `ChromaPassageSearch` | `-embedding_function: ONNXMiniLM_L6_V2` (CPU, loaded from disk only), `-collection`, `-chunks: dict` | `search_passages(query, k=3) -> list`, `rebuild(version_id) -> None` |
| `PassageSearch` | `-vectorizer: TfidfVectorizer`, `-matrix`, `-version_id: str` | `search_passages(query, k=3) -> list`, `rebuild(version_id) -> None` |
| `KnowledgeStore` | `db_path: str` | `active_version() -> SourceVersion`, `chunks(version_id) -> list`, `save_snapshot(version, chunks) -> None` |

`ResearchGraph` aggregates the four agents as its nodes. `RetrievalAgent` uses a `SearchBackend` (`ChromaPassageSearch` by default, or `PassageSearch`), which reads from `KnowledgeStore`. All agents call the model through `LLMClient`.

## 5. Stubs and fakes

Until the real parts are ready, owners build against these contracts using:

- **Stub agents**, which return fixed, schema-valid dicts. The M1 skeleton graph runs end to end with stubs.
- **`FakeLLM`**, which implements `complete_json` and returns fixed JSON (or deliberately broken JSON, to test the repair path). CI uses only the `FakeLLM`.
