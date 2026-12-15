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


def verified_claim_ids(state: dict) -> set[str]:
    """IDs of the claims the previous review verified.

    WriterAgent.normalize_draft copies these claims unchanged into the next draft
    and never gives their IDs to new claims, so a verified ID still means the same
    text and citations. Re-reviewing them only adds noise: the model sometimes
    rejects a sentence it verified one round earlier, and a limitation then
    releases nothing.
    """
    verdict = state.get("verdict")
    if verdict is None:
        return set()
    return set(verdict.supported_claim_ids) - {i.claim_id for i in verdict.issues}


def keep_verified(draft: Draft | None, state: dict) -> Verdict:
    """The verdict when the model cannot review: not approved, and no issues, so the
    router ends the run in a limitation, which still releases the verified claims."""
    verified = verified_claim_ids(state)
    kept = [c.claim_id for c in draft.claims if c.claim_id in verified] if draft else []
    return Verdict(approved=False, issues=[], missing_facets=[], supported_claim_ids=kept)


class ReflectionAgent(BaseAgent):
    def __init__(self, client_factory=LLMClient, max_model_calls: int = 12):
        self.client_factory = client_factory
        self.max_model_calls = max_model_calls

    def run(self, state: dict) -> dict:
        calls = state["model_calls"]

        remaining = self.max_model_calls - calls
        if remaining <= 0:
            return {
                "verdict": keep_verified(state.get("draft"), state),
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

        # Claims verified in the last review stay verified. The model still sees every
        # claim, so it judges new claims in the same context as before, but it cannot
        # un-verify an unchanged claim. With no new claim, no call is needed.
        verified = verified_claim_ids(state)
        kept = [c.claim_id for c in draft.claims if c.claim_id in verified]
        to_review = [c for c in draft.claims if c.claim_id not in verified]
        if not to_review:
            verdict = Verdict(approved=True, issues=[], missing_facets=[], supported_claim_ids=kept)
            return {"verdict": validate_review(verdict, draft, state), "model_calls": calls}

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
            reviewed = client.complete_json(PROMPT, user_msg, Verdict)
        except ModelFailure:
            return {"verdict": keep_verified(draft, state), "model_calls": calls + client.calls}

        review_ids = {c.claim_id for c in to_review}
        verdict = Verdict(
            approved=reviewed.approved,
            issues=[i for i in reviewed.issues if i.claim_id not in verified],
            missing_facets=reviewed.missing_facets,
            supported_claim_ids=kept
            + [cid for cid in reviewed.supported_claim_ids if cid in review_ids],
        )
        verdict = validate_review(verdict, draft, state)

        return {
            "verdict": verdict,
            "model_calls": calls + client.calls,
        }
