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
