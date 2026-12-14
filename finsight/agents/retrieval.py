import json
from pathlib import Path

from finsight.agents.base import BaseAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Facet, Passage, Record
from finsight.tools import SearchBackend

PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "retrieval.md").read_text(
    encoding="utf-8"
)


class QueryRewrite(Record):
    queries: dict[str, list[str]]


class RelevanceFilter(Record):
    relevant_chunk_ids: list[str]


def balanced_evidence(passages: list[Passage], facet_ids: list[str], limit: int) -> list[Passage]:
    """Allocate distinct passages round-robin across represented facets."""
    ranked = sorted(passages, key=lambda p: (-p.score, p.chunk_id, p.facet_id))
    selected: list[Passage] = []
    seen: set[str] = set()
    pools = {fid: [p for p in ranked if p.facet_id == fid] for fid in facet_ids}
    # Give facets with fewer distinct candidates first choice of shared chunks.
    order = sorted(pools, key=lambda f: (len({p.chunk_id for p in pools[f]}), f))
    while len(selected) < limit:
        before = len(selected)
        for fid in order:
            if len(selected) >= limit:
                break
            for passage in pools[fid]:
                if passage.chunk_id not in seen:
                    selected.append(passage)
                    seen.add(passage.chunk_id)
                    break
        if len(selected) == before:
            break
    return sorted(selected, key=lambda p: (-p.score, p.chunk_id))


class RetrievalAgent(BaseAgent):
    def __init__(
        self,
        search: SearchBackend,
        client_factory=LLMClient,
        max_model_calls: int = 12,
        max_evidence: int = 8,
    ):
        self.search = search
        self.client_factory = client_factory
        self.max_model_calls = max_model_calls
        self.max_evidence = max_evidence

    @staticmethod
    def rewrite_queries(client, question: str, facets: list[Facet]) -> QueryRewrite:
        """Task 1: rewrite each facet into search queries. Raises ModelFailure.

        Also used by eval/run_eval.py, so Recall@3 measures the real prompt.
        """
        facet_data = [{"facet_id": f.facet_id, "description": f.description} for f in facets]
        user_msg = json.dumps({"question": question, "facets": facet_data})
        return client.complete_json(
            PROMPT + "\n\nPerform Task 1: Query Rewriting.", user_msg, QueryRewrite
        )

    def run(self, state: dict) -> dict:
        calls = state["model_calls"]
        existing_evidence: list[Passage] = list(state.get("evidence") or [])
        retrieval_count = state.get("retrieval_count", 0)
        verdict = state.get("verdict")

        remaining = self.max_model_calls - calls
        if remaining < 2:
            return {"evidence": existing_evidence, "model_calls": self.max_model_calls}

        client = self.client_factory(remaining)

        # Determine which facets to search
        if verdict is not None and verdict.missing_facets:
            facets = [f for f in state["facets"] if f.facet_id in verdict.missing_facets]
        else:
            facets = list(state["facets"])

        if not facets:
            return {
                "queries": {},
                "evidence": existing_evidence,
                "retrieval_count": retrieval_count,
                "model_calls": calls,
            }

        # Step 1: Query rewrite
        facet_data = [{"facet_id": f.facet_id, "description": f.description} for f in facets]
        try:
            rewrite = self.rewrite_queries(client, state["question"], facets)
        except ModelFailure:
            return {
                "queries": {},
                "evidence": existing_evidence,
                "retrieval_count": retrieval_count + (1 if verdict is not None else 0),
                "model_calls": calls + client.calls,
            }

        # Execute searches
        all_passages: list[Passage] = []
        for facet in facets:
            queries = rewrite.queries.get(facet.facet_id, [])
            for query in queries:
                results = self.search.search_passages(query)
                for p in results:
                    tagged = p.model_copy(update={"facet_id": facet.facet_id})
                    all_passages.append(tagged)

        if not all_passages:
            return {
                "queries": rewrite.queries,
                "evidence": existing_evidence,
                "retrieval_count": retrieval_count + (1 if verdict is not None else 0),
                "model_calls": calls + client.calls,
            }

        # Step 2: Relevance filter
        passage_data = [
            {
                "chunk_id": p.chunk_id,
                "text": p.text,
                "heading_path": p.heading_path,
                "facet_id": p.facet_id,
            }
            for p in all_passages
        ]
        filter_msg = json.dumps(
            {"question": state["question"], "facets": facet_data, "passages": passage_data}
        )
        try:
            filtered = client.complete_json(
                PROMPT + "\n\nPerform Task 2: Relevance Filtering.",
                filter_msg,
                RelevanceFilter,
            )
        except ModelFailure:
            return {
                "queries": rewrite.queries,
                "evidence": existing_evidence,
                "retrieval_count": retrieval_count + (1 if verdict is not None else 0),
                "model_calls": calls + client.calls,
            }

        relevant_ids = set(filtered.relevant_chunk_ids)
        relevant = [p for p in all_passages if p.chunk_id in relevant_ids]

        # Allocate the limited packet across facets rather than only by score.
        # Keep candidates separately by facet until allocation; a shared chunk
        # should not eliminate a different facet's other relevant passages.
        capped = balanced_evidence(
            [*existing_evidence, *relevant],
            [f.facet_id for f in state["facets"]],
            self.max_evidence,
        )

        return {
            "queries": rewrite.queries,
            "evidence": capped,
            "retrieval_count": retrieval_count + (1 if verdict is not None else 0),
            "model_calls": calls + client.calls,
        }
