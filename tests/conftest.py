import pytest

from finsight.models import (
    Claim,
    Draft,
    Facet,
    IssueType,
    Passage,
    ReviewIssue,
    Verdict,
)

VERSION_ID = "v-2024-01"


@pytest.fixture
def sample_facets():
    return [
        Facet(facet_id="F1", description="Monthly fees", answerable=True),
        Facet(facet_id="F2", description="Transaction limits", answerable=True),
        Facet(facet_id="F3", description="Included services", answerable=True),
    ]


@pytest.fixture
def sample_evidence():
    return [
        Passage(
            chunk_id=f"{VERSION_ID}-{i:04d}",
            version_id=VERSION_ID,
            heading_path=f"Section {i}",
            position=i,
            text=f"Evidence text for chunk {i}.",
            score=0.8 - i * 0.1,
            facet_id=f"F{i + 1}",
        )
        for i in range(3)
    ]


@pytest.fixture
def sample_draft(sample_evidence):
    return Draft(
        claims=[
            Claim(
                claim_id="C1",
                facet_id="F1",
                text="Monthly fees vary by account type.",
                chunk_ids=[sample_evidence[0].chunk_id],
            ),
            Claim(
                claim_id="C2",
                facet_id="F2",
                text="Transactions are limited per month.",
                chunk_ids=[sample_evidence[1].chunk_id],
            ),
        ],
        gaps=["Included services"],
    )


@pytest.fixture
def sample_verdict_approved():
    return Verdict(
        approved=True,
        issues=[],
        missing_facets=[],
        supported_claim_ids=["C1", "C2"],
    )


@pytest.fixture
def sample_verdict_rejected():
    return Verdict(
        approved=False,
        issues=[
            ReviewIssue(
                claim_id="C2",
                issue_type=IssueType.UNSUPPORTED,
                feedback="Passage does not mention transaction limits.",
            )
        ],
        missing_facets=["F3"],
        supported_claim_ids=["C1"],
    )
