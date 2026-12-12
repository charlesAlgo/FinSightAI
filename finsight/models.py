from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Facet(Record):
    facet_id: Text
    description: Text
    answerable: bool


class Plan(Record):
    facets: list[Facet] = Field(max_length=4)
    answerable: bool
    scope_note: Text

    @model_validator(mode="after")
    def check_facets(self) -> Self:
        if self.answerable and not self.facets:
            raise ValueError("An answerable plan needs at least one facet")
        if self.answerable and any(not facet.answerable for facet in self.facets):
            raise ValueError("All facets of an accepted plan must be in scope")
        for field in ("facet_id", "description"):
            values = {getattr(f, field).casefold() for f in self.facets}
            if len(values) != len(self.facets):
                raise ValueError(f"Duplicate facet {field}")
        return self


class Passage(Record):
    chunk_id: Text
    version_id: Text
    heading_path: Text
    position: int
    text: Text
    score: float = Field(ge=0)
    facet_id: str


class Claim(Record):
    claim_id: Text
    facet_id: Text
    text: Text
    chunk_ids: list[str] = Field(min_length=1)


class Draft(Record):
    claims: list[Claim] = Field(min_length=1)
    gaps: list[str] = Field(default_factory=list)

    def answer_text(self) -> str:
        return "\n\n".join(claim.text for claim in self.claims)


class IssueType(StrEnum):
    UNCITED = "UNCITED"
    UNSUPPORTED = "UNSUPPORTED"
    OVERSTATED = "OVERSTATED"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"


class ReviewIssue(Record):
    claim_id: Text
    issue_type: IssueType
    feedback: Text


class Verdict(Record):
    approved: bool
    issues: list[ReviewIssue]
    missing_facets: list[str]
    supported_claim_ids: list[str]


class Citation(Record):
    chunk_id: Text
    heading_path: str
    source_url: str
    snapshot_date: str


class FinalResponse(Record):
    status: Text
    answer_text: str
    citations: list[Citation]
    limitations: list[str]
