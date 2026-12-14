import json
from pathlib import Path

from finsight.agents.base import BaseAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Draft, IssueType, ReviewIssue, Verdict

PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "reflection.md").read_text(
    encoding="utf-8"
)


def validate_review(verdict: Verdict, draft: Draft, state: dict) -> Verdict:
    """Enforce coverage and citation invariants without overriding semantic rejection."""
    evidence = state.get("evidence") or []
    evidence_ids = {p.chunk_id for p in evidence}
    available_facets = {p.facet_id for p in evidence}
    facets = {f.facet_id for f in state.get("facets") or [] if f.answerable}
    issues = list(verdict.issues)
    missing = set(verdict.missing_facets) & facets
    rejected = {i.claim_id for i in issues}
    supported = []
    counts = {c.claim_id: sum(x.claim_id == c.claim_id for x in draft.claims) for c in draft.claims}
    for claim in draft.claims:
        cid = claim.claim_id
        if cid in rejected:
            continue
        if not claim.chunk_ids or not set(claim.chunk_ids).issubset(evidence_ids):
            kind, feedback = IssueType.UNCITED, "Citations must refer to available passages."
        elif counts[cid] != 1 or claim.facet_id not in facets:
            kind, feedback = IssueType.UNSUPPORTED, "Use a unique claim ID and a planned facet."
        elif cid not in verdict.supported_claim_ids:
            kind, feedback = IssueType.UNSUPPORTED, "The reviewer did not verify this claim."
        else:
            supported.append(claim)
            continue
        issues.append(ReviewIssue(claim_id=cid, issue_type=kind, feedback=feedback))
    covered = {c.facet_id for c in supported}
    missing -= covered
    for fid in sorted(facets - covered):
        if fid not in available_facets or fid in missing:
            missing.add(fid)
            if not any(
                i.issue_type == IssueType.MISSING_EVIDENCE and i.claim_id == fid for i in issues
            ):
                issues.append(
                    ReviewIssue(
                        claim_id=fid,
                        issue_type=IssueType.MISSING_EVIDENCE,
                        feedback="Retrieve supporting evidence for this facet.",
                    )
                )
        elif not any(c.facet_id == fid for c in draft.claims):
            issues.append(
                ReviewIssue(
                    claim_id=fid,
                    issue_type=IssueType.UNSUPPORTED,
                    feedback="The draft omitted this facet despite available candidate evidence.",
                )
            )
    return Verdict(
        approved=(
            verdict.approved
            and not issues
            and not missing
            and covered == facets
            and len(supported) == len(draft.claims)
        ),
        issues=issues,
        missing_facets=sorted(missing),
        supported_claim_ids=[c.claim_id for c in supported],
    )


class ReflectionAgent(BaseAgent):
    def __init__(self, client_factory=LLMClient, max_model_calls: int = 12):
        self.client_factory = client_factory
        self.max_model_calls = max_model_calls

    def run(self, state: dict) -> dict:
        calls = state["model_calls"]

        remaining = self.max_model_calls - calls
        if remaining <= 0:
            return {
                "verdict": Verdict(
                    approved=False, issues=[], missing_facets=[], supported_claim_ids=[]
                ),
                "model_calls": self.max_model_calls,
            }

        draft = state.get("draft")
        if draft is None:
            # The Writer failed, so there is nothing to review. Do not call the model.
            return {
                "verdict": Verdict(
                    approved=False, issues=[], missing_facets=[], supported_claim_ids=[]
                ),
                "model_calls": calls,
            }

        client = self.client_factory(remaining)
        evidence = {p.chunk_id: p for p in state.get("evidence") or []}
        facets = {f.facet_id: f.description for f in state.get("facets") or []}
        # Pair each claim with its actual citations. Avoid asking a small model
        # to cross-reference a large, unrelated packet of passages and IDs.
        claims_data = [
            {
                "claim_id": c.claim_id,
                "facet_id": c.facet_id,
                "facet": facets.get(c.facet_id, "Unknown facet"),
                "text": c.text,
                "cited_passages": [
                    {"chunk_id": cid, "text": evidence[cid].text}
                    for cid in dict.fromkeys(c.chunk_ids)
                    if cid in evidence
                ],
            }
            for c in draft.claims
        ]
        user_msg = json.dumps({"claims": claims_data})

        try:
            verdict = client.complete_json(PROMPT, user_msg, Verdict)
        except ModelFailure:
            return {
                "verdict": Verdict(
                    approved=False, issues=[], missing_facets=[], supported_claim_ids=[]
                ),
                "model_calls": calls + client.calls,
            }

        verdict = validate_review(verdict, draft, state)

        return {
            "verdict": verdict,
            "model_calls": calls + client.calls,
        }
