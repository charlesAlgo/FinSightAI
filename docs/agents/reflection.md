# Reflection Agent

**Owner:** Role D · **Code:** `finsight/agents/reflection.py` · **Prompt:** `finsight/prompts/reflection.md` · **Source:** design document v2.0, section 5.4

## Job

The Reflection Agent checks **every claim**. Is it cited? Does the cited text support it? Are qualifiers such as "always" justified? It also checks that **every planned facet** is answered or marked as a gap.

A claim verified in the previous review **stays verified**. The model still sees every claim, so it judges new claims in the same context, but a verdict cannot un-verify an unchanged claim. The Writer copies verified claims into the next draft unchanged (`normalize_draft`) and never gives their IDs to new claims, so a verified claim ID always means the same text and citations. If every claim in a draft was already verified, the review makes no model call. If the model call fails or the call budget is spent, the verdict keeps the verified claims and has no issues, so the run ends in a limitation that still releases them.

| Item | Detail |
| --- | --- |
| Reads | `question`, `facets`, `draft`, `evidence` |
| Writes | `verdict`: `approved`, `issues` (claim ID, issue type, feedback), `missing_facets`, `supported_claim_ids` (and `model_calls`) |
| Model calls | At most 1 per review (**temperature 0**); none when every claim was already verified |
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
| Verified claims survive a model that flips, and are kept on a model failure or a spent budget; the Writer never reuses a verified claim's ID; a limitation releases claims verified in an earlier round and names the facets it could not answer | Unit (`tests/test_verified_claims.py`) |

## Notes

- **False-approval rate: not measured.** `eval/defective_drafts.json` was not created before submission (NFR-03).
- **Verified claims stay verified** (15 December 2026). The model used to reject, in a later round, sentences it had verified earlier with the same text and citations, so limitations released nothing. See Job above and [EVALUATION.md](../EVALUATION.md#test-cases).
- **The reviewer also judges a claim against its facet.** The prompt asks whether the claim "addresses its facet", so a facet that asks for more than the article holds (for example "typical fee structure") gets faithful claims rejected. The Planner now writes narrower facets ([planner.md](planner.md), failure mode 3), but the reviewer prompt is unchanged.
- **Prompt notes.** Each claim is sent with only its own cited passages, not the whole evidence packet, so the small model does not have to cross-reference IDs. The prompt's examples teach that a faithful restatement is supported and that changing "may" into "always" is `OVERSTATED`.
