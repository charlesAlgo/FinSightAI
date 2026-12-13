import time
from pathlib import Path
from tempfile import TemporaryDirectory

from finsight.agents.planner import PlannerAgent
from finsight.agents.reflection import ReflectionAgent
from finsight.agents.retrieval import RetrievalAgent
from finsight.agents.writer import WriterAgent
from finsight.graph import run
from finsight.kb.ingest import load_snapshot
from finsight.kb.store import KnowledgeStore
from finsight.tools.chroma_search import ChromaPassageSearch


with TemporaryDirectory() as temp_dir:
    db_path = Path(temp_dir) / "finsight.sqlite"

    load_snapshot(Path("data/snapshot"), db_path)

    store = KnowledgeStore(db_path)
    version = store.active_version()

    search = ChromaPassageSearch(store)
    search.rebuild(version.version_id)

    planner = PlannerAgent()
    retriever = RetrievalAgent(search=search)
    writer = WriterAgent()
    reflector = ReflectionAgent()

    question = (
        "What should I compare when researching a fixed "
        "monthly chequing package and a pay-per-transaction "
        "account?"
    )

    print("QUESTION:", question, flush=True)
    print("Running FinSight with ChromaDB...", flush=True)

    start = time.perf_counter()

    result = run(
        question,
        planner,
        retriever,
        writer,
        reflector,
    )

    elapsed = time.perf_counter() - start

    print("\nFINAL RESPONSE:")

    if result is not None:
        print(result.model_dump_json(indent=2))
    else:
        print("No final response returned.")

    print(f"\nTotal latency: {elapsed:.2f} seconds")
