import json
from pathlib import Path

from finsight.agents.base import BaseAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Draft, Verdict

PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "writer.md").read_text(encoding="utf-8")


def _build_feedback(verdict: Verdict) -> str:
    lines = ["Reviewer feedback:"]
    for issue in verdict.issues:
        lines.append(f"- {issue.claim_id}: [{issue.issue_type.value}] {issue.feedback}")
    if verdict.missing_facets:
        lines.append(f"- Missing facets: {', '.join(verdict.missing_facets)}")
    return "\n".join(lines)


def normalize_draft(draft: Draft, state: dict) -> Draft | None:
    """Keep valid supported claims across revisions; recalculate structural gaps."""
    facets = state.get("facets") or []
    facet_ids = {f.facet_id for f in facets}
    evidence_ids = {p.chunk_id for p in state.get("evidence") or []}
    previous = state.get("draft")
    verdict = state.get("verdict")
    preserved = []
    if previous is not None and verdict is not None:
        rejected = {i.claim_id for i in verdict.issues}
        preserved = [
            c
            for c in previous.claims
            if c.claim_id in verdict.supported_claim_ids
            and c.claim_id not in rejected
            and c.facet_id in facet_ids
            and set(c.chunk_ids).issubset(evidence_ids)
        ]
    covered = {c.facet_id for c in preserved}
    claims = list(preserved)
    # A new claim never takes the ID of a claim the last review verified, even one
    # dropped here. ReflectionAgent relies on this: a verified ID means unchanged text.
    used_ids = {c.claim_id for c in claims}
    if verdict is not None:
        used_ids |= set(verdict.supported_claim_ids)
    for claim in draft.claims:
        if claim.facet_id not in facet_ids or claim.facet_id in covered:
            continue
        if not set(claim.chunk_ids).issubset(evidence_ids):
            continue
        cid = claim.claim_id
        while cid in used_ids:
            cid += "-new"
        claims.append(
            claim.model_copy(
                update={"claim_id": cid, "chunk_ids": list(dict.fromkeys(claim.chunk_ids))}
            )
        )
        used_ids.add(cid)
        covered.add(claim.facet_id)
    if not claims:
        return None
    return Draft(claims=claims, gaps=[f.description for f in facets if f.facet_id not in covered])


class WriterAgent(BaseAgent):
    def __init__(self, client_factory=LLMClient, max_model_calls: int = 12):
        self.client_factory = client_factory
        self.max_model_calls = max_model_calls

    def run(self, state: dict) -> dict:
        calls = state["model_calls"]
        revision_count = state.get("revision_count", 0)
        is_revision = state.get("draft") is not None

        remaining = self.max_model_calls - calls
        if remaining <= 0:
            return {"draft": state.get("draft"), "model_calls": self.max_model_calls}

        client = self.client_factory(remaining)

        evidence_data = [
            {"chunk_id": p.chunk_id, "text": p.text, "facet_id": p.facet_id}
            for p in (state.get("evidence") or [])
        ]
        facet_data = [
            {"facet_id": f.facet_id, "description": f.description} for f in state.get("facets", [])
        ]
        user_msg = json.dumps(
            {
                "question": state["question"],
                "facets": facet_data,
                "evidence": evidence_data,
            }
        )

        previous_draft = state.get("draft")
        verdict = state.get("verdict")

        if previous_draft is not None:
            user_msg += "\n\nPrevious draft:\n"
            user_msg += previous_draft.model_dump_json()

        if verdict is not None:
            user_msg += "\n\n" + _build_feedback(verdict)
            user_msg += "\n\nPrevious review:\n"
            user_msg += verdict.model_dump_json()

        try:
            draft = client.complete_json(PROMPT, user_msg, Draft)
        except ModelFailure:
            return {
                "draft": state.get("draft"),
                "revision_count": revision_count,
                "model_calls": calls + client.calls,
            }

        return {
            "draft": normalize_draft(draft, state),
            "revision_count": revision_count + (1 if is_revision else 0),
            "model_calls": calls + client.calls,
        }
