# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

FinSight AI v2 is a four-agent research assistant built on LangGraph. A research analyst asks a banking question. The system answers only from one pinned snapshot of the FCAC article "Chequing accounts", and every claim cites the passage it came from.

As of 9 December 2026 the repository holds the design docs, the GitHub workflow, a package stub and one smoke test. Most modules in `docs/ARCHITECTURE.md` do not exist yet. The build window is 10 to 12 December 2026, with feature freeze at 9:00 PM on 12 December. 13 December is for testing and documentation only (`docs/ROADMAP.md`). After the freeze, accept bug fixes only.

The source of truth for design decisions is `docs/`, built from `docs/FinSight_AI_v2_System_Design.docx`. Change the Markdown files, not the .docx. Read `docs/ARCHITECTURE.md` and `docs/INTERFACES.md` before writing code.

## Commands

Python 3.11. Settings come from `.env` (copy `.env.example`). Only `LLM_BASE_URL` changes between the GPU laptop and Colab.

```bash
pip install -e ".[dev]"                  # install the package and dev tools
ruff check .                             # lint (CI runs this)
ruff format .                            # format
pytest                                   # all tests except real-model tests (the CI setting)
pytest tests/test_graph.py::test_name    # a single test
pytest -m llm                            # real-model tests; needs Ollama running locally
ollama pull qwen2.5:7b-instruct          # the 4-bit model all agents share
streamlit run app/streamlit_app.py       # UI (once Role E has built it)
python eval/run_eval.py                  # Recall@3 and other metrics (once Role B has built it)
```

`pyproject.toml` sets `-m "not llm"` by default. A later `-m llm` on the command line overrides it.

## Architecture (big picture)

There are five layers, and each layer only calls the layer below it. Streamlit UI → `ResearchGraph` (LangGraph `StateGraph` + `InMemorySaver`) → four agent nodes → `PassageSearch` (TF-IDF) and `LLMClient` → SQLite knowledge base and Ollama serving Qwen2.5-7B-Instruct.

- **Graph** (`finsight/graph.py`). It has six nodes: `plan → retrieve → write → review`, plus two end nodes, `release` and `limitation`. Routers are plain Python functions with no model calls. They read the state and return the name of the next node. The full routing table is in `docs/ARCHITECTURE.md`. Every row of it needs a unit test.
- **Loops.** `review → write` runs at most 2 times (`revision_count`). `review → retrieve` runs at most once (`retrieval_count`), and only for `verdict.missing_facets`. When `model_calls` reaches 12, any node routes to `limitation`. Also pass `recursion_limit` (around 20) to `invoke` as a safety net.
- **State** (`finsight/state.py`). There is one `ResearchState` TypedDict. A node returns only the fields it changed, and LangGraph merges them. Every node that calls the model must increment `model_calls`.
- **Agents** (`finsight/agents/`). Each one subclasses the abstract `BaseAgent` and exposes `run(state) -> dict`. Prompts live in `finsight/prompts/<agent>.md`. Every model output goes through `LLMClient.complete_json(system, user, schema)`. That call validates against a Pydantic v2 schema and makes one repair retry. If the JSON is still invalid, the run ends in `limitation`.
- **Search** (`finsight/tools/search.py`) is deterministic. It uses TF-IDF with cosine similarity, returns positive scores only and breaks ties by chunk ID. Evidence is capped at 8 passages, each tagged with its facet.
- **Release rule.** Only `release` and `limitation` build `FinalResponse`. `limitation` releases only the claims listed in `verdict.supported_claim_ids`, plus a statement of what is missing. The analyst never receives an unchecked claim or a blank answer.
- **Knowledge base** (`finsight/kb/`). Ingestion runs offline, once per snapshot. A run only reads the knowledge base and never writes to it.

## Invariants that are easy to break

- `finsight/models.py` and `finsight/state.py` are frozen after Milestone 1. The interface contracts in `docs/INTERFACES.md` are frozen too. Changing any of them needs a PR labelled `interface-change`, approved by Role E and by every owner who uses that interface.
- Privacy (NFR-06): during a run, make no external API calls and write no question to disk. Use `InMemorySaver` only. Never add a paid or hosted model API.
- The Planner and Reflection agents run at temperature 0 (NFR-07). The Writer must use only the evidence packet, never the model's own knowledge.
- A valid chunk ID alone does not support a claim. The reviewer must read the cited text.
- CI has no GPU. Unit tests use a `FakeLLM` that returns fixed JSON. Tests that need the real model are marked `@pytest.mark.llm`.
- A prompt change affects other agents. Record the reason in the PR and label it `prompt-change`.

## Repository workflow

- `main` is protected by a ruleset. Nobody pushes to it directly. A PR needs one approval from another role, green `lint-and-test` and `pr-title` checks, and resolved conversations. A new push dismisses earlier approvals. Merges are squash only, and the PR title becomes the commit message on `main`.
- Branch names: `feat/<role>-<topic>` (for example `feat/b-query-rewrite`), `fix/<topic>`, `docs/<topic>`. Commits and PR titles follow Conventional Commits, for example `feat(retrieval): add per-facet query rewrite`.
- Every task is one issue, with a milestone (M0 to M4) and a role label (`role-a` to `role-e`). The full process and the definition of done are in `CONTRIBUTING.md`.
- Each module's Markdown doc (see the table in `README.md`) must be updated in the same PR as the code.
- **Attribution:** commits, pushes and PRs are authored by the developer only. Never add a `Co-Authored-By: Claude` trailer, a "Generated with Claude Code" line, or any other mention of Claude as a contributor.
