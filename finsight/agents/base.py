from abc import ABC, abstractmethod
from typing import TypedDict

from finsight.models import Facet


class PlannerState(TypedDict):
    """Fields read from the team's larger ResearchState."""

    question: str
    model_calls: int


class PlanUpdate(TypedDict):
    facets: list[Facet]
    answerable: bool
    scope_note: str
    model_calls: int


class BaseAgent(ABC):
    @abstractmethod
    def run(self, state: PlannerState) -> dict:
        """Return a partial graph-state update."""
