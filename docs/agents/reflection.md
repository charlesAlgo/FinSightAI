# Reflection Agent

**Owner:** Rananjay Chauhan (Role D) · **Code:** `finsight/agents/reflection.py` · **Prompt:** `finsight/prompts/reflection.md` · **Source:** design document v2.0, section 5.4

## Job

The Reflection Agent checks **every claim**. Is it cited? Does the cited text support it? Are qualifiers such as "always" justified? It also checks that **every planned facet** is answered or marked as a gap.

| Item | Detail |
| --- | --- |
| Reads | `question`, `facets`, `draft`, `evidence` |
| Writes | `verdict`: `approved`, `issues` (claim ID, issue type, feedback), `missing_facets`, `supported_claim_ids` (and `model_calls`) |
| Model calls | 1 per review (**temperature 0**) |
| Interface | `IReview`: `run(state) -> {verdict, model_calls}` |

## Issue types

| Type | Meaning | What the graph does next |
| --- | --- | --- |
| `UNCITED` | A factual claim has no chunk ID | Back to Writer (if `revision_count < 2`) |
| `UNSUPPORTED` | The cited text does not say what the claim says | Back to Writer (if `revision_count < 2`) |
| `OVERSTATED` | A qualifier such as "always" or "never" goes beyond the cited text | Back to Writer (if `revision_count < 2`) |
| `MISSING_EVIDENCE` | A planned facet has no supporting passage | Back to Retrieval for the facets in `missing_facets` (if `retrieval_count < 1`) |

When the limits are reached, the run ends in `limitation`. Only the claims in `supported_claim_ids` are released.

## Rules

- **A valid chunk ID alone does not support a claim.** The reviewer must read the cited text.
- The reviewer uses its own prompt and temperature 0. It shares model weights with the Writer, so the risk of shared blind spots is handled by seeded defective drafts and a human audit (see [DECISIONS.md](../DECISIONS.md), ADR-005).

## Tests

| Test | Type |
| --- | --- |
| Each issue type detected with a `FakeLLM` | Unit |
| `supported_claim_ids` and `missing_facets` filled correctly | Unit |
| Seeded defective drafts (`eval/defective_drafts.json`): approves **no more than 1 of 10** | Evaluation (NFR-03) |
| Case 2: overstated "always" is flagged and the graph returns to the Writer | Integration |
| Case 3: missing price ends in a limitation | Integration |

## Notes

_Rananjay (Role D): add prompt notes and the measured false-approval rate here._
