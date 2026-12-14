# Planner Agent

**Owner:** Role A · **Code:** `finsight/agents/planner.py` · **Prompt:** `finsight/prompts/planner.md` · **Source:** design document v2.0, section 5.1

## Job

The Planner splits the question into **1 to 4 facets** and decides whether the FCAC article can answer it. The facet list becomes the reviewer's checklist.

| Item | Detail |
| --- | --- |
| Reads | `question` |
| Writes | `facets`, `answerable`, `scope_note` (and `model_calls`) |
| Model calls | 1 (temperature 0) |
| Interface | `IPlan`: `run(state) -> {facets, answerable, scope_note, model_calls}` |

## Example

"Fixed monthly package or pay-per-transaction?" becomes three facets:

1. expected transaction volume
2. included services
3. charges for going over the limit

## Scope rules: when the Planner stops the run

The Planner sets `answerable = false` and writes a `scope_note` when the question needs facts the source cannot hold. Examples:

- **Today's price at a named bank.** The snapshot is dated and holds no current prices (Case 3).
- **Personal investment advice**, for example "Which bank stock should I buy?" (Case 5).

When `answerable` is false, the router sends the run straight to `limitation`, **with no search**. The `scope_note` is shown to the analyst to explain why. See [RESPONSIBLE_AI.md](../RESPONSIBLE_AI.md).

## Output schema

A list of `Facet` objects (`facet_id`, `description`, `answerable`), plus `answerable: bool` and `scope_note: str`. The output is validated with Pydantic through `LLMClient.complete_json`. See [INTERFACES.md](../INTERFACES.md).

## Tests

| Test | Type |
| --- | --- |
| Facet extraction with a `FakeLLM` (1 to 4 facets, schema-valid) | Unit |
| Out-of-scope question returns `answerable = false` and a `scope_note` | Unit |
| Case 3: missing price ends in a limitation with no search | Integration |
| Case 5: out-of-scope question ends in a limitation that explains why | Integration |

## Prompt changes

Record the reason for every prompt change in the pull request, and label it `prompt-change`. The facet list drives the Retrieval, Writer and Reflection agents.

## Notes

### Prompt design

- The question is treated as data, and instructions inside it are ignored.
- The prompt asks for 1 to 4 facets, numbered F1, F2 and so on. It spells out the three Case 1 facets, so the reviewer's checklist matches the design.
- The Planner rejects requests that need live facts, a specific bank's prices, personal investment advice, or anything else outside the article. It also rejects a mixed request if any part of it needs another source.
- Each run is one call at temperature 0, with about 500 input tokens and 50 to 200 output tokens. A call takes 4 to 7 s on an RTX 4070 Ti SUPER, or about 10 s for the first call after the model loads.

### Measured behaviour (13 December 2026, Qwen2.5-7B-Instruct through Ollama)

| Questions | Result |
| --- | --- |
| Case 1 | Answerable, with the three designed facets |
| Case 3 (exact fee at a named bank today) | Not answerable. The scope note says the article has no live prices for specific banks. Correct |
| Case 5 (which bank stock to buy) | Not answerable. The scope note says investment recommendations are out of scope. Correct |
| The 10 questions in `eval/labels.json`, all answerable from the article | 5 accepted (Q01, Q03, Q05, Q09, Q10), with 2 or 3 facets each. **5 rejected** (Q02, Q04, Q06, Q07, Q08) |

### Known failure modes

1. **It rejects in-scope questions: half of the eval set.** The Planner decides whether the article covers a question without seeing the article, so it guesses. Its scope notes say the article "does not cover", or "likely does not cover", minimum balances, teller-assisted versus self-serve transactions, fee changes, ATM fees and overdraft protection. Each of these has its own section in the snapshot. A rejected run ends in a limitation with no search, so the analyst gets no answer to a question the source can answer. A possible fix, which would be a `prompt-change` and has not been made because of the freeze: give the Planner the snapshot's heading paths, so it judges scope against what the article contains, and let it reject only for the listed reasons.
2. **Facet wording is not fully stable.** At temperature 0, the same question sometimes gets slightly different wording. In one session, two calls with the same question in a row gave "for the account holder" and "for the customer". The cause was not isolated. The wording feeds the query rewrites, so the evidence, and with it the outcome of the run, can change (see Case 1 in [EVALUATION.md](../EVALUATION.md#test-cases)).
3. Some facets read as instructions ("Identify the definition of ...", "Determine if ...") rather than as the evidence to look for. No harm seen so far, but it makes query rewriting less predictable.
