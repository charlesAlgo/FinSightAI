"""LangGraph workflow: build_graph, routers, end nodes, and run()."""

import time
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from finsight.config import Settings
from finsight.kb.models import SourceVersion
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
        has_missing = bool(verdict.missing_facets) or any(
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


def _evidence_map(state: dict) -> dict[str, str]:
    """chunk_id -> heading_path for every passage in the evidence packet."""
    return {p.chunk_id: p.heading_path for p in state.get("evidence") or []}


def _citations(claims, state: dict, source: SourceVersion | None) -> list[Citation]:
    """One Citation per distinct chunk cited by the given claims."""
    headings = _evidence_map(state)
    if source is not None:
        url = source.url
        snapshot_date = source.fetched_at.date().isoformat()
    else:
        url = ""
        snapshot_date = state.get("snapshot_version_id", "")

    citations: list[Citation] = []
    seen: set[str] = set()
    for claim in claims:
        for cid in claim.chunk_ids:
            if cid in seen:
                continue
            seen.add(cid)
            citations.append(
                Citation(
                    chunk_id=cid,
                    heading_path=headings.get(cid, ""),
                    source_url=url,
                    snapshot_date=snapshot_date,
                )
            )
    return citations


def _facet_names(state: dict, facet_ids: list[str]) -> list[str]:
    names = {f.facet_id: f.description for f in state.get("facets") or []}
    return [names.get(fid, fid) for fid in facet_ids]


def release_node(state: dict, source: SourceVersion | None = None) -> dict:
    draft = state["draft"]
    return {
        "status": "released",
        "final_response": FinalResponse(
            status="released",
            answer_text=draft.answer_text(),
            citations=_citations(draft.claims, state, source),
            limitations=[],
        ),
    }


def limitation_node(state: dict, source: SourceVersion | None = None) -> dict:
    draft = state.get("draft")
    verdict = state.get("verdict")
    scope_note = state.get("scope_note", "")

    supported_ids = set(verdict.supported_claim_ids) if verdict is not None else set()
    if verdict is not None:
        rejected_ids = {issue.claim_id for issue in verdict.issues}
        supported_ids.difference_update(rejected_ids)

    evidence_ids = set(_evidence_map(state))
    supported = (
        [
            c
            for c in draft.claims
            if c.claim_id in supported_ids and set(c.chunk_ids).issubset(evidence_ids)
        ]
        if draft
        else []
    )

    limitations: list[str] = []
    if not supported:
        if not state.get("answerable", False) and scope_note:
            # The Planner stopped the run: its note says why (Cases 3 and 5).
            limitations.append(scope_note)
        else:
            limitations.append("The system could not produce a verified answer.")
            if verdict is not None and verdict.issues:
                limitations.append(
                    "The reviewer could not match the drafted claims to the source text."
                )
    elif scope_note and not state.get("answerable", False):
        # For an accepted plan the scope note only summarises the plan; it is not a limitation.
        limitations.append(scope_note)

    missing_ids = list(verdict.missing_facets) if verdict is not None else []
    if missing_ids:
        missing = _facet_names(state, missing_ids)
        limitations.append("No supporting evidence was found for: " + "; ".join(missing))

    if supported:
        # A partial answer names the planned facets it could not answer (NFR-10).
        answered = {c.facet_id for c in supported}
        unverified = [
            f.facet_id
            for f in state.get("facets") or []
            if f.answerable and f.facet_id not in answered and f.facet_id not in missing_ids
        ]
        if unverified:
            names = "; ".join(_facet_names(state, unverified))
            limitations.append("The reviewer could not verify an answer for: " + names)

    return {
        "status": "limited",
        "final_response": FinalResponse(
            status="limited",
            answer_text="\n\n".join(c.text for c in supported),
            citations=_citations(supported, state, source),
            limitations=limitations,
        ),
    }


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------


def build_graph(
    planner,
    retriever,
    writer,
    reflector,
    settings: Settings | None = None,
    source: SourceVersion | None = None,
):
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

    def traced(name, node):
        def wrapped(state):
            started = time.perf_counter()
            update = node(state)
            calls = update.get("model_calls", state["model_calls"])
            elapsed = time.perf_counter() - started
            entry = f"{name}: {elapsed:.2f}s | model calls: {calls}"
            return {**update, "trace": [*state.get("trace", []), entry]}

        return wrapped

    g = StateGraph(ResearchState)
    g.add_node("plan", traced("plan", planner.run))
    g.add_node("retrieve", traced("retrieve", retriever.run))
    g.add_node("write", traced("write", writer.run))
    g.add_node("review", traced("review", reflector.run))
    # source gives every citation its link and snapshot date (NFR-08).
    g.add_node("release", traced("release", lambda state: release_node(state, source)))
    g.add_node("limitation", traced("limitation", lambda state: limitation_node(state, source)))

    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", _route_plan, ["retrieve", "limitation"])
    g.add_conditional_edges("retrieve", _route_retrieve, ["write", "limitation"])
    g.add_edge("write", "review")
    g.add_conditional_edges("review", _route_review, ["release", "write", "retrieve", "limitation"])
    g.add_edge("release", END)
    g.add_edge("limitation", END)

    return g.compile(checkpointer=MemorySaver())


def run_detailed(
    question: str,
    planner,
    retriever,
    writer,
    reflector,
    settings: Settings | None = None,
    source: SourceVersion | None = None,
):
    if settings is None:
        settings = Settings()
    graph = build_graph(planner, retriever, writer, reflector, settings, source)

    initial_state: ResearchState = {
        "run_id": uuid.uuid4().hex,
        "question": question,
        "snapshot_version_id": source.version_id if source is not None else "",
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

    config = {"configurable": {"thread_id": initial_state["run_id"]}, "recursion_limit": 20}
    return graph.invoke(initial_state, config=config)


def run(
    question: str,
    planner,
    retriever,
    writer,
    reflector,
    settings: Settings | None = None,
    source: SourceVersion | None = None,
):
    """Keep the existing IResearch response contract unchanged."""
    result = run_detailed(question, planner, retriever, writer, reflector, settings, source)
    return result.get("final_response")
