# FinSight AI

**Financial insights powered by AI.** FinSight AI is a four-agent research assistant built on LangGraph. A research analyst asks a banking question, such as how to compare two chequing accounts. The system answers from a saved snapshot of the Financial Consumer Agency of Canada (FCAC) article "Chequing accounts". Every factual claim cites the passage it was written from, and a second agent checks the claim before release.

> Status: **v2.0 in development** (Team 3). M1 and M2 foundations complete — agents, search, and graph passing CI. Parts C–E in progress. Feature freeze is Saturday 12 December 2026. See [docs/ROADMAP.md](docs/ROADMAP.md) and [#10](https://github.com/charlesAlgo/FinSightAI/issues/10) for remaining work.

## What version 2 does

Version 1 used two agents (research and reflection) run in a fixed order by a plain Python driver. Version 2 splits the work across four agents that run as nodes in a LangGraph state graph:

| Agent | Job |
| --- | --- |
| **Planner** | Breaks the question into 1 to 4 facets. Stops questions the source cannot answer. |
| **Retrieval** | Rewrites each facet into search queries in FCAC wording. Keeps only relevant passages (up to 8). |
| **Writer** | Writes a cited answer for each facet and revises it when asked. |
| **Reflection** | Checks every claim against its cited passage, and every facet against the plan. |

The main improvement is that the workflow can go back. If the reviewer finds overstated claims, the graph returns to the Writer (at most 2 revisions). If the reviewer finds missing evidence, the graph returns to Retrieval for one more search. Every run ends in a **release** (an approved answer) or a **limitation** (only the supported claims, plus a plain statement of what is missing).

![Architecture](docs/images/architecture.png)

## Technology stack

| Concern | Choice | Why |
| --- | --- | --- |
| Language | Python 3.11 | Everyone knows it, and every library below supports it |
| Orchestration | LangGraph | Graph with conditional edges, typed shared state, in-memory checkpointer |
| Model | Qwen2.5-7B-Instruct (4-bit, through Ollama) | Runs locally on an 8 GB GPU and follows JSON instructions well |
| Model server | Ollama, OpenAI-compatible endpoint | Same setup on the GPU laptop and in Colab; only the base URL changes |
| Schemas | Pydantic v2 | Validates every agent output before it enters the state |
| Search | ChromaDB + all-MiniLM-L6-v2 embeddings (default); scikit-learn `TfidfVectorizer` as the baseline | Embeddings match paraphrases; exact ranking with chunk-ID tie-breaks keeps it reproducible; the model is downloaded at setup, never during a run (ADR-010) |
| Storage | SQLite | One file, no server, easy to inspect |
| UI | Streamlit | Fast to build; shows the answer, citations and run trace |
| Quality | pytest, ruff, GitHub Actions | Tests and linting run on every pull request |

Everything is open source and runs on hardware the team already owns. The total cost is $0 (see [docs/COST.md](docs/COST.md)).

## Quick start

Full instructions, including Colab, are in [docs/SETUP.md](docs/SETUP.md).

```bash
git clone https://github.com/charlesAlgo/FinSightAI.git
cd FinSightAI
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env

ollama pull qwen2.5:7b-instruct
pytest                       # unit tests (no model needed)
streamlit run app/streamlit_app.py
```

## Documentation

| Document | What it covers | Owner role |
| --- | --- | --- |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Branches, pull requests, reviews, merging, definition of done | E |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Layers, LangGraph workflow, routing rules, shared state | E |
| [docs/INTERFACES.md](docs/INTERFACES.md) | Interface contracts, domain and agent classes (frozen at M1) | E |
| [docs/agents/planner.md](docs/agents/planner.md) | Planner Agent | A |
| [docs/agents/retrieval.md](docs/agents/retrieval.md) | Retrieval Agent | B |
| [docs/agents/writer.md](docs/agents/writer.md) | Writer Agent | C |
| [docs/agents/reflection.md](docs/agents/reflection.md) | Reflection Agent | D |
| [docs/KNOWLEDGE_BASE.md](docs/KNOWLEDGE_BASE.md) | FCAC snapshot, ingestion, `SourceVersion` and `Chunk` | A |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture Decision Records | Each decision's owner |
| [docs/COST.md](docs/COST.md) | Money, compute per question, team time | C |
| [docs/NFR.md](docs/NFR.md) | Non-functional requirements and results | D |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Milestones, exit criteria, cut list | E |
| [docs/SETUP.md](docs/SETUP.md) | Local and Colab setup, hardware | C |
| [docs/TESTING.md](docs/TESTING.md) | Test levels and the five test cases | D |
| [docs/EVALUATION.md](docs/EVALUATION.md) | Metrics and recorded results | B |
| [docs/RESPONSIBLE_AI.md](docs/RESPONSIBLE_AI.md) | Privacy, transparency, scope rules | D |
| [docs/RISKS.md](docs/RISKS.md) | Risks and mitigations | E |
| [docs/FinSight_AI_v2_System_Design.docx](docs/FinSight_AI_v2_System_Design.docx) | The original v2.0 system design document these files were built from | E |

## Team

Roles are chosen at the M0 kickoff. Write your name and GitHub handle next to your role.

| Role | Area | Member | GitHub |
| --- | --- | --- | --- |
| A | Planner and knowledge base | Rostom Lamadrid | @rostomiii |
| B | Retrieval and evaluation | Charles Shalua | @charlesAlgo |
| C | Writer and model serving | Nicholas Gacia | @Nickychangua |
| D | Reflection and quality | Rananjay Chauhan | @Rananjay |
| E | Orchestration, UI and integration lead | Amaru Livermore | @MarsC0-Z |

## Scope and disclaimer

The research analyst is the only user. The only knowledge source is one dated snapshot of the FCAC article "Chequing accounts". Answers are **general information, not financial advice**. The system cannot give current prices at a named bank or personal investment advice, and it says so instead of guessing.

### Integration and evaluation (Part E)

The Streamlit sidebar identifies the active retrieval engine. ChromaDB embeddings are the
default (ADR-010); set `SEARCH_BACKEND=tfidf` in the shell to use the TF-IDF baseline for
comparison. The embedding model is downloaded once at setup
(`python -m finsight.tools.chroma_search --download`); during a run it is only read from disk.
The Run trace expander shows executed nodes, elapsed time per node and cumulative model calls.
See [Part E verification](docs/PART_E_VERIFICATION.md) for real-model tests, evaluation and release gates.

## Status at submission (15 December 2026)

Measured with Qwen2.5-7B-Instruct through Ollama and ChromaDB search. Details are in
[EVALUATION.md](docs/EVALUATION.md) and [NFR.md](docs/NFR.md).

- **Works:**
  - All five design cases pass the case runner's checks: an answer with citations, the revision loop, the re-retrieval loop, and two scope refusals.
  - Of the 10 eval questions, 6 are fully answered, 3 partly (the answer names the facets it could not verify) and 1 not at all.
  - Every run stays within the call budget and the 180 s limit.
  - CI is green.
- **Known issues:**
  - Recall@3 is 0.59, against a target of 0.80 (NFR-02).
  - The reviewer's false-approval rate (NFR-03) and groundedness (NFR-01, human audit) were not measured.
  - Q07 (ATM fees) releases no answer, because list items are stored as chunks without their heading ([retrieval.md](docs/agents/retrieval.md)).
  - Q09 misses the multi-product discount ([planner.md](docs/agents/planner.md)).
  - Results vary between machines and Ollama sessions, so each figure is one sample (NFR-07).
  - A model-call error ends a run in a limitation; this happened once in Case 2.
  - 1 real-model test failed once in 7 runs and could not be reproduced.
  - `finsight/evaluation.py` is not used by `eval/run_eval.py`, and expects a `question["id"]` field the labels do not have.
