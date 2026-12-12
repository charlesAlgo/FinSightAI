from typing import TypedDict

from finsight.models import Draft, Facet, FinalResponse, Passage, Verdict


class ResearchState(TypedDict):
    run_id: str
    question: str
    snapshot_version_id: str
    facets: list[Facet]
    answerable: bool
    scope_note: str
    queries: dict[str, list[str]]
    evidence: list[Passage]
    draft: Draft | None
    verdict: Verdict | None
    revision_count: int
    retrieval_count: int
    model_calls: int
    status: str
    final_response: FinalResponse | None
    trace: list[str]
