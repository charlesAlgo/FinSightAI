"""Recall@3 for passage search (NFR-02, docs/EVALUATION.md).

Recall@k for one facet = labelled relevant chunks retrieved / all labelled relevant
chunks. Two settings are scored:

- without rewriting (v1 baseline): the original question is the only query;
- with rewriting: the facet's rewritten queries, from the Retrieval Agent's real
  prompt; the retrieved set is the union of their top k.

Facets come from eval/labels.json, not from the Planner, so only retrieval is
measured. Rewrites are generated once per question and reused for every backend.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field

from finsight.agents.retrieval import RetrievalAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Facet
from finsight.tools import SearchBackend

Rewrites = dict[str, dict[str, list[str]]]  # question_id -> facet_id -> queries


class LabelledFacet(BaseModel):
    facet_id: str
    description: str
    relevant_chunk_ids: list[str] = Field(min_length=1)

    def to_facet(self) -> Facet:
        return Facet(facet_id=self.facet_id, description=self.description, answerable=True)


class LabelledQuestion(BaseModel):
    question_id: str
    question: str
    facets: list[LabelledFacet] = Field(min_length=1)


class Labels(BaseModel):
    version_id: str
    status: str
    note: str = ""
    questions: list[LabelledQuestion] = Field(min_length=1)


@dataclass(frozen=True)
class FacetScore:
    question_id: str
    facet_id: str
    recall: float
    retrieved: tuple[str, ...]


def load_labels(path: Path) -> Labels:
    return Labels.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def recall_at_k(retrieved: set[str], relevant: set[str]) -> float:
    if not relevant:
        raise ValueError("A facet needs at least one relevant chunk.")
    return len(retrieved & relevant) / len(relevant)


def retrieve(search: SearchBackend, queries: list[str], k: int) -> set[str]:
    ids: set[str] = set()
    for query in queries:
        ids.update(p.chunk_id for p in search.search_passages(query, k=k))
    return ids


def baseline_queries(question: LabelledQuestion, facet: LabelledFacet) -> list[str]:
    return [question.question]


def rewritten_queries(rewrites: Rewrites) -> Callable[[LabelledQuestion, LabelledFacet], list[str]]:
    def queries(question: LabelledQuestion, facet: LabelledFacet) -> list[str]:
        return rewrites.get(question.question_id, {}).get(facet.facet_id, [])

    return queries


def score_facets(
    search: SearchBackend,
    labels: Labels,
    queries_for: Callable[[LabelledQuestion, LabelledFacet], list[str]],
    k: int = 3,
) -> list[FacetScore]:
    scores = []
    for question in labels.questions:
        for facet in question.facets:
            retrieved = retrieve(search, queries_for(question, facet), k)
            scores.append(
                FacetScore(
                    question_id=question.question_id,
                    facet_id=facet.facet_id,
                    recall=recall_at_k(retrieved, set(facet.relevant_chunk_ids)),
                    retrieved=tuple(sorted(retrieved)),
                )
            )
    return scores


def average_recall(scores: list[FacetScore]) -> float:
    return sum(s.recall for s in scores) / len(scores)


def generate_rewrites(labels: Labels, client_factory=LLMClient) -> tuple[Rewrites, dict[str, str]]:
    """Rewrite every question's facets once.

    Returns the rewrites and, for each failed question ID, the reason. A question
    whose rewrite fails gets no queries, so its facets score 0.
    """
    rewrites: Rewrites = {}
    failed: dict[str, str] = {}
    for question in labels.questions:
        # One call plus one repair retry, as in the Retrieval Agent.
        client = client_factory(2)
        facets = [f.to_facet() for f in question.facets]
        try:
            rewrite = RetrievalAgent.rewrite_queries(client, question.question, facets)
        except ModelFailure as exc:
            cause = f" ({exc.__cause__!r})" if exc.__cause__ else ""
            failed[question.question_id] = f"{exc}{cause}"
            continue
        rewrites[question.question_id] = rewrite.queries
    return rewrites, failed
