"""Run the FinSight evaluation suites (docs/EVALUATION.md).

    python eval/run_eval.py                                # every suite
    python eval/run_eval.py --suite retrieval --no-rewrite # no model needed

Each suite is one function in SUITES. To add a suite (for example reviewer false
approvals on eval/defective_drafts.json), write it in its own module and register
it in SUITES; the retrieval suite does not need to change.
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from finsight.config import Settings
from finsight.eval_retrieval import (
    average_recall,
    baseline_queries,
    generate_rewrites,
    load_labels,
    rewritten_queries,
    score_facets,
)
from finsight.kb.ingest import load_snapshot
from finsight.kb.store import KnowledgeStore
from finsight.tools import build_search

REPO_ROOT = Path(__file__).resolve().parents[1]
LABELS = REPO_ROOT / "eval" / "labels.json"
SNAPSHOT_DIR = REPO_ROOT / "data" / "snapshot"

BACKENDS = {"tfidf": "TF-IDF (baseline)", "chroma": "Embeddings (ChromaDB)"}


def run_retrieval(args: argparse.Namespace) -> None:
    labels = load_labels(LABELS)
    k = Settings().k

    with TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "eval.sqlite"
        load_snapshot(SNAPSHOT_DIR, db_path)
        store = KnowledgeStore(db_path)
        version = store.active_version()
        if version.version_id != labels.version_id:
            raise SystemExit(
                f"eval/labels.json is for snapshot {labels.version_id}, "
                f"but the active snapshot is {version.version_id}. Relabel first."
            )

        searches = {}
        for name in BACKENDS:
            search = build_search(store, name)
            search.rebuild(version.version_id)
            searches[name] = search

        settings = {"without": baseline_queries}
        failed: dict[str, str] = {}
        if not args.no_rewrite:
            rewrites, failed = generate_rewrites(labels)
            settings["with"] = rewritten_queries(rewrites)

        results = {
            (backend, setting): score_facets(search, labels, queries_for, k)
            for backend, search in searches.items()
            for setting, queries_for in settings.items()
        }

    print(f"## Retrieval: average Recall@{k} per facet\n")
    print(
        f"Labels: {len(labels.questions)} questions, "
        f"{sum(len(q.facets) for q in labels.questions)} facets, status '{labels.status}'."
    )
    if labels.status != "reviewed":
        print("These results are provisional until the labels are reviewed.")
    if failed:
        print(f"Query rewriting failed for {len(failed)} question(s); their facets score 0:")
        for question_id, reason in failed.items():
            print(f"- {question_id}: {reason}")
    print()

    with_rw = "with" in settings
    header = "| Search | Without rewriting (v1 baseline) |"
    rule = "| --- | --- |"
    if with_rw:
        header += " With query rewriting |"
        rule += " --- |"
    print(header)
    print(rule)
    for backend, label in BACKENDS.items():
        row = f"| {label} |"
        for setting in settings:
            row += f" {average_recall(results[(backend, setting)]):.2f} |"
        print(row)

    print("\n### Per facet\n")
    columns = [(b, s) for b in BACKENDS for s in settings]
    print("| Question | Facet | " + " | ".join(f"{b} {s}" for b, s in columns) + " |")
    print("| --- | --- |" + " --- |" * len(columns))
    first = results[columns[0]]
    for i, score in enumerate(first):
        cells = " | ".join(f"{results[c][i].recall:.2f}" for c in columns)
        print(f"| {score.question_id} | {score.facet_id} | {cells} |")


SUITES = {"retrieval": run_retrieval}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the FinSight evaluation.")
    parser.add_argument(
        "--suite", choices=sorted(SUITES), action="append", help="suite to run (default: all)"
    )
    parser.add_argument(
        "--no-rewrite",
        action="store_true",
        help="retrieval: skip the query-rewriting rows, so no model is needed",
    )
    args = parser.parse_args()
    for name in args.suite or list(SUITES):
        SUITES[name](args)


if __name__ == "__main__":
    main()
