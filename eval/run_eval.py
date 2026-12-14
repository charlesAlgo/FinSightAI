"""Measure top-three recall against draft labels; no private user input."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from finsight.agents.retrieval import PROMPT, QueryRewrite
from finsight.evaluation import evaluate
from finsight.kb.ingest import load_snapshot
from finsight.kb.store import KnowledgeStore
from finsight.llm.client import LLMClient
from finsight.tools.search import PassageSearch

ROOT = Path(__file__).resolve().parents[1]


def model_rewrite(question):
    facets = [
        {"facet_id": f["facet_id"], "description": f["description"]} for f in question["facets"]
    ]
    return (
        LLMClient(2)
        .complete_json(
            PROMPT + "\n\nPerform Task 1: Query Rewriting.",
            json.dumps({"question": question["question"], "facets": facets}),
            QueryRewrite,
        )
        .queries
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["tfidf", "chroma", "both"], default="tfidf")
    parser.add_argument("--baseline-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    labels = json.loads((ROOT / "eval/labels.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "eval.sqlite"
        load_snapshot(ROOT / "data/snapshot", db)
        store = KnowledgeStore(db)
        version = store.active_version()
        known = {c.chunk_id for c in store.chunks(version.version_id)}
        if labels["snapshot_version_id"] != version.version_id or any(
            cid not in known
            for q in labels["questions"]
            for f in q["facets"]
            for cid in f["relevant_chunk_ids"]
        ):
            raise ValueError("Labels do not match the active snapshot.")
        # Use identical rewrites for both backends for a fair comparison.
        rewrites = (
            {} if args.baseline_only else {q["id"]: model_rewrite(q) for q in labels["questions"]}
        )

        def lookup(q):
            return rewrites[q["id"]]

        rewrite = None if args.baseline_only else lookup
        result = {
            "snapshot": version.version_id,
            "label_status": labels["label_status"],
            "model": os.getenv("MODEL_NAME", "qwen2.5:7b-instruct"),
            "rewrites": rewrites,
            "backends": {},
        }
        for backend in ["tfidf", "chroma"] if args.backend == "both" else [args.backend]:
            if backend == "chroma":
                from finsight.tools.chroma_search import ChromaPassageSearch

                search = ChromaPassageSearch(store)
            else:
                search = PassageSearch(store)
            search.rebuild(version.version_id)
            result["backends"][backend] = evaluate(search, labels, rewrite)
    text = json.dumps(result, indent=2)
    print(text)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
