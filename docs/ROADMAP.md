# Roadmap

**Owner:** Role E · **Source:** design document v2.0, section 13

All building finishes on **Saturday 12 December 2026**. **Sunday 13 December** is only for testing, results and documentation. Each milestone has exit criteria. If they are not met, the team uses the [cut list](#cut-list).

Each milestone is a GitHub milestone. Every issue belongs to one of them.

## M0 Kickoff: Wednesday 9 December (evening)

**Goal:** Agree on the design and pick roles.

- [ ] Roles assigned (names in [README.md](../README.md#team) and handles in `.github/CODEOWNERS`)
- [x] Repository created
- [x] Design document approved (ADRs in [DECISIONS.md](DECISIONS.md) move from Proposed to Accepted)

## M1 Foundations: Thursday 10 December

**Goal:** Contracts and a skeleton that runs end to end.

- [x] `models.py` and `state.py` merged and **frozen**
- [x] Graph compiles and runs with stub agents
- [x] FCAC snapshot ingested into SQLite
- [ ] Ollama serves Qwen on the laptop; the Colab notebook works
- [x] Test labels drafted
- [x] CI passing

## M2 Working agents: Friday 11 December

**Goal:** Each agent works with the real model.

- [x] All four agents pass unit tests with a fake LLM
- [x] Recall@3 measured with and without query rewriting
- [x] Streamlit shows the answer and citations
- [x] Case 1 passes end to end

## M3 Integration and freeze: Saturday 12 December

**Goal:** Full graph with loops; feature freeze.

- [x] Case 2 (revision loop) and Case 4 (re-retrieval loop) pass
- [x] Case 3 and Case 5 end in a limitation
- [x] Latency and call budget checked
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

Status on 15 December 2026: the ticked items above were verified with the real model (see
[EVALUATION.md](EVALUATION.md) and [NFR.md](NFR.md)). Still open: handles in `.github/CODEOWNERS`,
the Colab check (dropped, NFR-12), the `v2.0-rc` and `v2.0` tags (the freeze was not tagged on
12 December), the reviewer false-approval test and the human audit (M4), the demo rehearsal and
the submission itself.
See [Part E verification](PART_E_VERIFICATION.md) for the release gate and evidence checklist.
