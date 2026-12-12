# Responsible AI

**Owner:** Rananjay Chauhan (Role D) · **Source:** design document v2.0, NFR-06, NFR-10 and the scope rules in section 5.1

## 1. Who the system is for

The only user is a **research analyst**. FinSight AI helps them research how to compare chequing accounts. It is not a consumer product and gives no personal financial advice.

## 2. What the system knows, and what it doesn't

- The only knowledge source is **one dated snapshot** of the Financial Consumer Agency of Canada (FCAC) article "Chequing accounts".
- It does **not** know current prices at any named bank, and does not give personal investment advice.
- Version 2 changes how the system reasons, not what it knows.

## 3. Scope rules (Planner)

The Planner stops a run **before any search** when the question needs facts the source cannot hold. Examples:

| Question | Why it is out of scope | Outcome |
| --- | --- | --- |
| "What is the exact monthly fee at a named bank today?" | The snapshot is dated and holds no current prices | Limitation (Case 3) |
| "Which bank stock should I buy?" | Personal investment advice | Limitation (Case 5) |

The limitation states plainly what could not be answered and why.

## 4. Grounding and honesty

- The Writer uses **only** the evidence packet. Every factual claim cites the chunk IDs it came from.
- The Reflection Agent reads the cited text. A valid chunk ID alone does not count as support.
- Facets without evidence are reported as **gaps** and are never hidden or guessed.
- If review fails within the loop limits, only the claims the reviewer marked as supported are released. The analyst never receives an unchecked claim or a blank answer.
- Every released claim shows its chunk ID, heading path, source link and snapshot date (NFR-08).

## 5. Transparency (NFR-10)

- Every answer is labelled as **general information, not financial advice**.
- Limitations say **what is missing and why**.
- The UI shows the run trace, so the analyst can see which steps ran and why.

## 6. Privacy (NFR-06)

- Real enquiries run **only on the local machine**, with the local model served by Ollama.
- **No question is written to disk.** Run state lives in LangGraph's `InMemorySaver` only.
- **No external API calls during a run.** No paid or hosted model API is used, because it would send analyst enquiries to a third party.
- Google Colab is used **for test questions only**, never for real enquiries.

Reviewers check these points in every pull request (see [NFR.md](NFR.md#reviewer-checklist)).

## 7. Known limitations

- **Shared blind spots.** The Writer and the reviewer share one model, so the reviewer may agree with the writer's mistakes. This is mitigated by a separate prompt, temperature 0, seeded defective drafts and a human audit of held-out answers.
- **Narrow coverage.** The system covers one article, with no current prices.
- **Lexical search.** A paraphrase with little vocabulary overlap may miss a passage. Query rewriting and the re-retrieval loop reduce this, and Recall@3 measures it.
- **No history.** No run history is kept between sessions, and a crash loses the run.
