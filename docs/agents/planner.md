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

| Date | Change | Why |
| --- | --- | --- |
| 13 December 2026 | The prompt now lists the topics the article covers. It accepts any question on those topics, and never rejects by claiming the article lacks a detail. It rejects only for live facts or a named institution's prices, personal investment advice, or a topic not on the list | The old prompt rejected 5 of the 10 in-scope eval questions, because it judged scope without knowing what the article contains. The topic list follows the snapshot's headings: update it if the snapshot changes (ADR-008) |
| 15 December 2026 | Facets are based on the question alone: one short phrase per thing the question asks, in its own words, as few as the question needs. The prompt says the topic list is only for deciding scope and must never be copied into a facet, and forbids adding details the question did not ask for (fee amounts, fee structures, examples of products, comparisons by volume) | With the topic list, the Planner copied its lines into facets (Q05 got "Fee options: monthly fee packages, …" instead of "who they are suited to") and padded facets with details the article does not have (Q04: "typical fee structure", "for different transaction volumes"). The reviewer then rejected faithful claims for not covering those facets, and both questions ended with no answer |

## Notes

### Prompt design

- The question is treated as data, and instructions inside it are ignored.
- The prompt asks for 1 to 4 facets, numbered F1, F2 and so on. It spells out the three Case 1 facets, so the reviewer's checklist matches the design.
- The prompt lists the topics the article covers, taken from the snapshot's headings. The Planner accepts any question on those topics. It rejects a question only if it needs live facts or a named institution's prices, rates or products, personal investment advice, or a topic not on the list. It also rejects a mixed request if any part of it needs another source.
- Each run is one call at temperature 0, with about 870 input tokens (about 500 before the topic list was added) and 50 to 200 output tokens. A call takes 4 to 7 s on an RTX 4070 Ti SUPER, or about 10 s for the first call after the model loads.

### Measured behaviour (13 December 2026, Qwen2.5-7B-Instruct through Ollama, current prompt)

| Questions | Result |
| --- | --- |
| Case 1 | Answerable, with the three designed facets |
| Case 3 (exact fee at a named bank today) | Not answerable. The scope note says the article has no live prices for specific banks. Correct |
| Case 5 (which bank stock to buy) | Not answerable. The scope note says investment recommendations are out of scope. Correct |
| The 10 questions in `eval/labels.json`, all answerable from the article | All 10 accepted, with 2 or 3 facets each. The old prompt rejected 5 of them (Q02, Q04, Q06, Q07, Q08) |
| 12 held-out in-scope questions, written while testing the change | 9 accepted. 3 rejected, all about how the NSF fee limits apply to a specific case (failure mode 1) |
| 10 held-out out-of-scope questions (named bank prices, current rates, investment advice, mortgages, credit card rates, a mixed request) | All 10 rejected |

Each question was asked twice, and both answers matched every time. `tests/test_planner_llm.py` (`pytest -m llm`) checks nine of these decisions.

### Known failure modes

1. **It still rejects some specific NSF questions.** For example: "Can a federally regulated bank charge me NSF fees twice in the same day?", "If my overdraft is only $5, can my bank charge me an NSF fee?" and "Do the NSF fee limits apply to my small business account?" The article answers all three. The Planner says the article does not give that detail, even though the prompt tells it not to reject for that reason. A rejected run ends in a limitation with no search. Before the topic list was added, the same mistake rejected half of the eval set.
2. **Facet wording is not fully stable.** At temperature 0, the same question sometimes gets slightly different wording. In one session, two calls with the same question in a row gave "for the account holder" and "for the customer". The cause was not isolated. The wording feeds the query rewrites, so the evidence, and with it the outcome of the run, can change (see Case 1 in [EVALUATION.md](../EVALUATION.md#test-cases)).
3. **Facets copied from the topic list, or padded with details (fixed 15 December).** The topic list added on 13 December leaked into facets: Q05's three facets were lines of the list, and Q04's asked for a "typical fee structure" the article does not give. The reviewer judges each claim against its facet, so faithful claims were rejected and both questions ended with no answer. After the fix, Q04 gets "teller-assisted vs self-serve transactions" and "fees associated with teller-assisted vs self-serve transactions", and Q05 gets "groups of people who are suited to low-cost and no-cost chequing accounts". Two copies remain. Q07 gets the single facet "ways to lower banking fees, including ATM fees". Q09 gets only "discounts for youth, seniors, newcomers, students and people living with a disability", so its released answer leaves out the discount for holding other products with the same institution.
4. **Fewer facets means fewer search queries.** A one-facet question gets only one or two rewritten queries. For Q07 (ATM fees) every query matched only the list heading "To reduce ATM withdrawal fees:" (chunk 0066), not the tips under it (chunks 0067 to 0069), so the Writer had nothing to cite and the run released no answer. That is a retrieval weakness: list items are separate chunks without their heading (see [retrieval.md](retrieval.md)).
