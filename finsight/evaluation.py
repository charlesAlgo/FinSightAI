"""Pure retrieval evaluation helpers, independent of the language model."""


def recall_at_3(retrieved, relevant):
    expected = set(relevant)
    if not expected:
        raise ValueError("A facet must have at least one relevant chunk.")
    return len(set(retrieved[:3]) & expected) / len(expected)


def rank_queries(search, queries):
    scores = {}
    for query in queries:
        for p in search.search_passages(query, k=3):
            scores[p.chunk_id] = max(scores.get(p.chunk_id, 0), p.score)
    return sorted(scores, key=lambda cid: (-scores[cid], cid))[:3]


def evaluate(search, labels, rewrite):
    rows = []
    for question in labels["questions"]:
        queries = rewrite(question) if rewrite else {}
        baseline = rank_queries(search, [question["question"]])
        for facet in question["facets"]:
            expected = facet["relevant_chunk_ids"]
            rewritten = (
                rank_queries(search, queries.get(facet["facet_id"], [])) if rewrite else None
            )
            rows.append(
                {
                    "question_id": question["id"],
                    "facet_id": facet["facet_id"],
                    "relevant": expected,
                    "baseline_ids": baseline,
                    "baseline_recall": recall_at_3(baseline, expected),
                    "rewrite_ids": rewritten,
                    "rewrite_recall": (
                        recall_at_3(rewritten, expected) if rewritten is not None else None
                    ),
                }
            )
    return {
        "facets": rows,
        "baseline_average": sum(r["baseline_recall"] for r in rows) / len(rows),
        "rewrite_average": sum(r["rewrite_recall"] for r in rows) / len(rows) if rewrite else None,
    }
