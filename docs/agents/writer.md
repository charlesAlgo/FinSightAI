# Writer Agent

**Owner:** Nicholas Gacia (Role C) · **Code:** `finsight/agents/writer.py` · **Prompt:** `finsight/prompts/writer.md` · **Source:** design document v2.0, section 5.3

## Job

The Writer writes **one or more claims per facet**. Every claim lists the chunk IDs that support it. Facets without evidence are written as **explicit gaps**.

| Item | Detail |
| --- | --- |
| Reads | `question`, `facets`, `evidence`; on a revision, also the reviewer's feedback (`verdict`) |
| Writes | `draft` (claims and gaps), `revision_count` (and `model_calls`) |
| Model calls | 1 per draft or revision |
| Interface | `IDraft`: `run(state) -> {draft, revision_count, model_calls}` |

## Rules

- **Never use knowledge that is not in the evidence packet.** Every factual statement must come from a cited passage.
- **Separate a package allowance from the charge for exceeding it.** This is the most common mistake in fee comparisons.
- A facet with no supporting evidence goes into `draft.gaps`. It is never filled with a guess.

## Revisions (revision loop)

When the reviewer finds issues other than missing evidence and `revision_count < 2`, the graph returns here with feedback. `build_feedback(verdict)` turns the reviewer's `ReviewIssue` list (claim ID, issue type, feedback) into instructions for the revision. Each revision increments `revision_count`. After 2 revisions the run ends in `limitation`.

## Output schema

`Draft` with `claims: list[Claim]` (`claim_id`, `facet_id`, `text`, `chunk_ids`) and `gaps: list[str]`. See [INTERFACES.md](../INTERFACES.md).

## Tests

| Test | Type |
| --- | --- |
| Draft with claims and chunk IDs from a `FakeLLM` | Unit |
| Facets without evidence become gaps | Unit |
| Revision uses reviewer feedback and increments `revision_count` | Unit |
| Case 1: fee-structure comparison, end to end | Integration |
| Latency per call and per run | Measurement (see [COST.md](../COST.md), [NFR.md](../NFR.md)) |

## Notes

_Nicholas (Role C): add prompt notes and the measured token counts and latency here._
