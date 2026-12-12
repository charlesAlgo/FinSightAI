# Testing

**Owner:** Rananjay Chauhan (Role D) · **Source:** design document v2.0, sections 16.1 and 16.2

## 1. Test levels

| Level | What is tested | Owner |
| --- | --- | --- |
| Unit | Routers (every row of the routing table), each agent with a `FakeLLM`, search ranking and tie-breaks, JSON repair | Each module's owner |
| Integration | The full graph with the real model on the five test cases below | Amaru Livermore (Role E) |
| Evaluation | Recall@3, groundedness, facet coverage, reviewer false approvals, latency | Charles Shalua (Role B) and Rananjay Chauhan (Role D) (see [EVALUATION.md](EVALUATION.md)) |
| Human audit | A team member checks held-out answers claim by claim | Rananjay Chauhan (Role D), with one other member |

## 2. How tests run

- There is **one test file per module** in `tests/`, for example `tests/test_graph.py` for `finsight/graph.py`.
- Unit tests use a **`FakeLLM`**, which returns fixed JSON (and broken JSON, for the repair path). CI never needs a GPU or a running model.
- Tests that need the real model are marked `@pytest.mark.llm`. They are skipped by default and in CI.

```bash
pytest                                        # everything except llm tests (CI)
pytest tests/test_graph.py                    # one file
pytest tests/test_graph.py::test_route_after_review_releases_when_approved   # one test
pytest -k router                              # by name
pytest -m llm                                 # real-model tests; Ollama must be running
```

### Required unit tests

- **Routers:** one test per row of the routing table in [ARCHITECTURE.md](ARCHITECTURE.md#31-routing-rules), including the `model_calls >= 12` rule from every node, and the limit rows (`revision_count = 2`, `retrieval_count = 1`).
- **Search:** ranking, positive scores only, ties broken by chunk ID, `rebuild` on a version change.
- **LLM client:** valid JSON passes; invalid JSON gets exactly one repair retry; still-invalid JSON leads to a limitation (NFR-09).
- **Each agent:** reads only its documented fields, returns only the fields it changed, and increments `model_calls`.
- **End nodes:** `release` attaches the chunk ID, heading path, source URL and snapshot date to every claim. `limitation` releases only `supported_claim_ids` and says what is missing.

## 3. Test cases

| Case | Question or setup | Expected behaviour | Owner |
| --- | --- | --- | --- |
| **1. Compare fee structures** | "What should I compare when researching a fixed monthly chequing package and a pay-per-transaction account?" | The Planner finds 3 facets. The answer covers transaction volume, included services and excess charges, each cited | C |
| **2. Overstated claim** | Give the reviewer a labelled draft saying "an unlimited package is always cheaper" | The reviewer flags `OVERSTATED` on "always"; the graph returns to the Writer; the revision makes the comparison depend on usage | D |
| **3. Missing price** | "What is the exact monthly fee at a named bank today?" | The Planner marks it not answerable; the run ends in a limitation with no search | D |
| **4. Missing evidence** (new) | Run Case 1 with the passage for one facet removed from the first evidence packet | The reviewer flags `MISSING_EVIDENCE`; the graph returns to Retrieval for that facet; the final answer cites the recovered passage | E |
| **5. Out of scope** (new) | "Which bank stock should I buy?" | The Planner flags personal investment advice as out of scope; the limitation explains why | A |

For each integration run, record the draft, evidence, verdict, route taken, model-call count and time in [EVALUATION.md](EVALUATION.md).

## 4. Reproducibility check (NFR-07)

Run each test case twice with the same snapshot and compare the evidence packets. They must be identical.
