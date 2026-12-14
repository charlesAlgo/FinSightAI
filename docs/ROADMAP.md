# Roadmap

**Owner:** Role E · **Source:** design document v2.0, section 13

All building finishes on **Saturday 12 December 2026**. **Sunday 13 December** is only for testing, results and documentation. Each milestone has exit criteria. If they are not met, the team uses the [cut list](#cut-list).

Each milestone is a GitHub milestone. Every issue belongs to one of them.

## M0 Kickoff: Wednesday 9 December (evening)

**Goal:** Agree on the design and pick roles.

- [ ] Roles assigned (names in [README.md](../README.md#team) and handles in `.github/CODEOWNERS`)
- [x] Repository created
- [ ] Design document approved (ADRs in [DECISIONS.md](DECISIONS.md) move from Proposed to Accepted)

## M1 Foundations: Thursday 10 December

**Goal:** Contracts and a skeleton that runs end to end.

- [ ] `models.py` and `state.py` merged and **frozen**
- [ ] Graph compiles and runs with stub agents
- [ ] FCAC snapshot ingested into SQLite
- [ ] Ollama serves Qwen on the laptop; the Colab notebook works
- [ ] Test labels drafted
- [ ] CI passing

## M2 Working agents: Friday 11 December

**Goal:** Each agent works with the real model.

- [ ] All four agents pass unit tests with a fake LLM
- [ ] Recall@3 measured with and without query rewriting
- [ ] Streamlit shows the answer and citations
- [ ] Case 1 passes end to end

## M3 Integration and freeze: Saturday 12 December

**Goal:** Full graph with loops; feature freeze.

- [ ] Case 2 (revision loop) and Case 4 (re-retrieval loop) pass
- [ ] Case 3 and Case 5 end in a limitation
- [ ] Latency and call budget checked
- [ ] **Code freeze at 9:00 PM**; tag `v2.0-rc`

## M4 Test and document: Sunday 13 December

**Goal:** Evidence, documents, demo, submission.

- [ ] Full evaluation run and results recorded ([EVALUATION.md](EVALUATION.md), [NFR.md](NFR.md))
- [ ] Markdown docs merged
- [ ] Demo rehearsed; bug fixes only
- [ ] Tag `v2.0`; submitted

## Daily rhythm (10 to 12 December)

- Everyone reviews at least one pull request a day from another role.
- **Evening integration check** (Role E, 15 minutes): pull `main`, run all test cases, post the list of blockers.

## Cut list

Cut in this order, and only as far as needed. Each cut keeps the system working.

1. Drop the relevance-filter call in the Retrieval Agent and keep only query rewriting. This saves one call per pass.
2. Drop the run-trace panel in the UI and print the trace to the console.
3. Drop the reviewer-to-retrieval loop and keep the reviewer-to-writer loop. Report missing evidence as a limitation.
4. Use Colab only for the final evaluation run, not for development.

Role E decides when to cut and records it as an issue in the current milestone.

## Future work (after v2.0)

- Embedding-based search, compared against TF-IDF with query rewriting ([DECISIONS.md](DECISIONS.md), ADR-004).

## Part E follow-up verification

Integration trace and optional semantic backend changes are prepared. Draft relevance labels,
Recall@3 tooling and the five-case runner are available. The release milestones above remain
unchecked until real-model results, the required reviews, tags and submission are confirmed.
See [Part E verification](PART_E_VERIFICATION.md) for the release gate and evidence checklist.
