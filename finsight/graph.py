"""LangGraph workflow: build_graph, routers, end nodes, and run()."""

import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from finsight.config import Settings
from finsight.models import Citation, FinalResponse, IssueType
from finsight.state import ResearchState

# ---------------------------------------------------------------------------
# Routers — plain Python, no model calls
# ---------------------------------------------------------------------------


def route_after_plan(state: dict, *, max_model_calls: int = 12) -> str:
    if state["model_calls"] >= max_model_calls:
        return "limitation"
    if not state.get("answerable"):
        return "limitation"
    if state.get("facets"):
        return "retrieve"
    return "limitation"


def route_after_retrieve(state: dict, *, max_model_calls: int = 12) -> str:
    if state["model_calls"] >= max_model_calls:
        return "limitation"
    if not state.get("evidence"):
        return "limitation"
    return "write"


def route_after_review(
    state: dict,
    *,
    max_model_calls: int = 12,
    max_retrievals: int = 1,
    max_revisions: int = 2,
) -> str:
    if state["model_calls"] >= max_model_calls:
        return "limitation"
    verdict = state.get("verdict")
    if verdict is not None and verdict.approved:
        return "release"
    if verdict is not None:
        has_missing = any(
            issue.issue_type == IssueType.MISSING_EVIDENCE for issue in verdict.issues
        )
        if has_missing and state.get("retrieval_count", 0) < max_retrievals:
            return "retrieve"
        if verdict.issues and state.get("revision_count", 0) < max_revisions:
            return "write"
    return "limitation"


# ---------------------------------------------------------------------------
# End nodes
# ---------------------------------------------------------------------------


def release_node(state: dict) -> dict:
    draft = state["draft"]
    evidence = state.get("evidence") or []
    version = state.get("snapshot_version_id", "")

    evidence_map: dict[str, dict] = {}
    for p in evidence:
        evidence_map[p.chunk_id] = {
            "heading_path": p.heading_path,
            "version_id": p.version_id,
        }

    citations = []
    seen_chunks: set[str] = set()
    for claim in draft.claims:
        for cid in claim.chunk_ids:
            if cid in seen_chunks:
                continue
            seen_chunks.add(cid)
            info = evidence_map.get(cid, {})
            citations.append(
                Citation(
                    chunk_id=cid,
                    heading_path=info.get("heading_path", ""),
                    source_url=info.get("source_url", ""),
                    snapshot_date=version,
                )
            )

    return {
        "status": "released",
        "final_response": FinalResponse(
            status="released",
            answer_text=draft.answer_text(),
            citations=citations,
            limitations=[],
        ),
    }


def limitation_node(state: dict) -> dict:
    draft = state.get("draft")
    verdict = state.get("verdict")
    evidence = state.get("evidence") or []
    version = state.get("snapshot_version_id", "")

    evidence_map: dict[str, dict] = {}
    for p in evidence:
        evidence_map[p.chunk_id] = {
            "heading_path": p.heading_path,
            "version_id": p.version_id,
        }

    supported_ids: set[str] = set()
    if verdict is not None:
        supported_ids = set(verdict.supported_claim_ids)

    answer_parts: list[str] = []
    citations: list[Citation] = []
    seen_chunks: set[str] = set()
    limitations: list[str] = []

    if draft is not None:
        supported_claims = [c for c in draft.claims if c.claim_id in supported_ids]
        if supported_claims:
            answer_parts = [c.text for c in supported_claims]
            for claim in supported_claims:
                for cid in claim.chunk_ids:
                    if cid in seen_chunks:
                        continue
                    seen_chunks.add(cid)
                    info = evidence_map.get(cid, {})
                    citations.append(
                        Citation(
                            chunk_id=cid,
                            heading_path=info.get("heading_path", ""),
                            source_url=info.get("source_url", ""),
                            snapshot_date=version,
                        )
                    )

    if not answer_parts:
        limitations.append("The system could not produce a verified answer.")
    else:
        scope_note = state.get("scope_note", "")
        if scope_note:
            limitations.append(scope_note)
        if verdict is not None and verdict.missing_facets:
            limitations.append("Missing evidence for: " + ", ".join(verdict.missing_facets))

    return {
        "status": "limited",
        "final_response": FinalResponse(
            status="limited",
            answer_text="\n\n".join(answer_parts),
            citations=citations,
            limitations=limitations,
        ),
    }


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------


def build_graph(planner, retriever, writer, reflector, settings: Settings | None = None):
    if settings is None:
        settings = Settings()

    def _route_plan(state: dict) -> str:
        return route_after_plan(state, max_model_calls=settings.max_model_calls)

    def _route_retrieve(state: dict) -> str:
        return route_after_retrieve(state, max_model_calls=settings.max_model_calls)

    def _route_review(state: dict) -> str:
        return route_after_review(
            state,
            max_model_calls=settings.max_model_calls,
            max_retrievals=settings.max_retrievals,
            max_revisions=settings.max_revisions,
        )

    g = StateGraph(ResearchState)
    g.add_node("plan", planner.run)
    g.add_node("retrieve", retriever.run)
    g.add_node("write", writer.run)
    g.add_node("review", reflector.run)
    g.add_node("release", release_node)
    g.add_node("limitation", limitation_node)

    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", _route_plan, ["retrieve", "limitation"])
    g.add_conditional_edges("retrieve", _route_retrieve, ["write", "limitation"])
    g.add_edge("write", "review")
    g.add_conditional_edges("review", _route_review, ["release", "write", "retrieve", "limitation"])
    g.add_edge("release", END)
    g.add_edge("limitation", END)

    return g.compile(checkpointer=MemorySaver())


def run(question: str, planner, retriever, writer, reflector, settings: Settings | None = None):
    if settings is None:
        settings = Settings()
    graph = build_graph(planner, retriever, writer, reflector, settings)

    initial_state: ResearchState = {
        "run_id": uuid.uuid4().hex,
        "question": question,
        "snapshot_version_id": "",
        "facets": [],
        "answerable": False,
        "scope_note": "",
        "queries": {},
        "evidence": [],
        "draft": None,
        "verdict": None,
        "revision_count": 0,
        "retrieval_count": 0,
        "model_calls": 0,
        "status": "running",
        "final_response": None,
        "trace": [],
    }

    config = {"configurable": {"thread_id": initial_state["run_id"]}}
    result = graph.invoke(initial_state, config=config, recursion_limit=20)
    return result.get("final_response")
