# Planner Agent

**Owner:** Rostom Lamadrid (Role A) · **Code:** `finsight/agents/planner.py` · **Prompt:** `finsight/prompts/planner.md` · **Source:** design document v2.0, section 5.1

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

_Rostom (Role A): add prompt design notes, known failure modes and measured behaviour here as the agent is built._
