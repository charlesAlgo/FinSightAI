"""Small opt-in reviewer check, independent of retrieval and graph execution."""

import pytest

from finsight.agents.reflection import ReflectionAgent
from finsight.models import Claim, Draft, Facet, IssueType, Passage


@pytest.mark.llm
@pytest.mark.parametrize("overstated", [False, True], ids=["supported", "overstated"])
def test_review_with_real_model(overstated):
    # Synthetic evidence for a controlled test, not injected into production search.
    text = (
        "If you make only a few transactions each month, you may not need unlimited transactions."
    )
    claim_text = "An unlimited package is always cheaper." if overstated else text
    state = {
        "question": "What should I compare when choosing a chequing account?",
        "model_calls": 0,
        "facets": [Facet(facet_id="F1", description="Monthly usage", answerable=True)],
        "evidence": [
            Passage(
                chunk_id="test-001",
                version_id="test-version",
                heading_path="Chequing accounts > Monthly usage",
                position=0,
                text=text,
                score=0.9,
                facet_id="F1",
            )
        ],
        "draft": Draft(
            claims=[Claim(claim_id="C1", facet_id="F1", text=claim_text, chunk_ids=["test-001"])]
        ),
    }
    verdict = ReflectionAgent().run(state)["verdict"]
    print("\nREVIEW:", verdict.model_dump_json(indent=2))
    if overstated:
        assert not verdict.approved
        assert "C1" not in verdict.supported_claim_ids
        assert any(i.issue_type == IssueType.OVERSTATED for i in verdict.issues)
    else:
        assert verdict.approved
        assert verdict.supported_claim_ids == ["C1"]
