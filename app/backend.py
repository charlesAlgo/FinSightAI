"""Builds the real pipeline once and exposes run_research(question).

This is the only place the UI touches finsight internals. The UI calls
run_research() and gets a FinalResponse back (IResearch in the design doc).
"""

import os
from pathlib import Path

import streamlit as st

from finsight.agents.planner import PlannerAgent
from finsight.agents.reflection import ReflectionAgent
from finsight.agents.retrieval import RetrievalAgent
from finsight.agents.writer import WriterAgent
from finsight.config import Settings
from finsight.graph import run_detailed
from finsight.kb.ingest import load_snapshot
from finsight.kb.store import KnowledgeStore
from finsight.llm.client import LLMClient
from finsight.models import FinalResponse
from finsight.tools.search import PassageSearch

REPO_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_DIR = REPO_ROOT / "data" / "snapshot"
DB_PATH = REPO_ROOT / "data" / "finsight.sqlite"


def use_fake() -> bool:
    return os.getenv("FINSIGHT_FAKE") == "1"


def build_pipeline(
    db_path: Path = DB_PATH, client_factory=LLMClient, search_backend: str | None = None
) -> dict:
    """Create the store, search index and four agents.

    Kept separate from the cached wrapper below so tests can call it
    with a fake client_factory and a temporary database.
    """
    settings = Settings()

    # The knowledge base must exist before search can read it.
    if not db_path.exists():
        load_snapshot(SNAPSHOT_DIR, db_path)
    store = KnowledgeStore(db_path)
    version = store.active_version()

    # Without rebuild(), search_passages() returns [] for every query.
    engine = search_backend or os.getenv("FINSIGHT_SEARCH", "tfidf")
    if engine == "tfidf":
        search = PassageSearch(store)
    elif engine == "chroma":
        from finsight.tools.chroma_search import ChromaPassageSearch

        search = ChromaPassageSearch(store)
    else:
        raise ValueError("FINSIGHT_SEARCH must be tfidf or chroma.")
    search.rebuild(version.version_id)

    return {
        "settings": settings,
        "version": version,
        "search_backend": engine,
        "planner": PlannerAgent(client_factory, settings.max_model_calls),
        "retriever": RetrievalAgent(
            search, client_factory, settings.max_model_calls, settings.max_evidence
        ),
        "writer": WriterAgent(client_factory, settings.max_model_calls),
        "reflector": ReflectionAgent(client_factory, settings.max_model_calls),
    }


@st.cache_resource(show_spinner="Loading the knowledge base...")
def get_pipeline(search_backend: str = "tfidf") -> dict:
    """Runs build_pipeline() once per server, not once per click."""
    return build_pipeline(search_backend=search_backend)


def run_research_detailed(question: str) -> tuple[FinalResponse, list[str]]:
    if use_fake():
        from fake_backend import fake_run

        response = fake_run(question)
        return response, [f"Simulated backend: {response.status} (no model calls)"]

    p = get_pipeline(os.getenv("FINSIGHT_SEARCH", "tfidf"))
    result = run_detailed(
        question,
        p["planner"],
        p["retriever"],
        p["writer"],
        p["reflector"],
        p["settings"],
        source=p["version"],
    )

    return result["final_response"], result["trace"]


def run_research(question: str) -> FinalResponse:
    return run_research_detailed(question)[0]


def source_info() -> str:
    """One line describing the source, for the sidebar."""
    if use_fake():
        return "Fake backend (FINSIGHT_FAKE=1). No model is called."
    pipeline = get_pipeline(os.getenv("FINSIGHT_SEARCH", "tfidf"))
    v = pipeline["version"]
    return f"{v.title}, snapshot of {v.fetched_at:%Y-%m-%d} | {pipeline['search_backend']}"
