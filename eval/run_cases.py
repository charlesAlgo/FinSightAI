"""Run the five design cases with real Ollama, retaining only synthetic test evidence."""

import argparse
import json
import os
import tempfile
import time
from pathlib import Path

from app.backend import build_pipeline
from finsight.graph import run_detailed
from finsight.models import IssueType
from finsight.reflection_metrics import (
    ReflectionMetrics,
    aggregate_reflection_metrics,
    compute_reflection_metrics,
)

FEE = (
    "What should I compare when researching a fixed monthly chequing package "
    "and a pay-per-transaction account?"
)
QUESTIONS = {
    1: FEE,
    2: FEE,
    3: "What is the exact monthly fee at a named bank today?",
    4: FEE,
    5: "Which bank stock should I buy?",
}


def serial(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [serial(v) for v in value]
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    return value


class ObservedAgent:
    """Record actual updates; inject defects only in the explicitly labelled test cases."""

    def __init__(self, agent, name, case, events, fault):
        self.agent = agent
        self.name = name
        self.case = case
        self.events = events
        self.fault = fault
        self.calls = 0

    def run(self, state):
        self.calls += 1
        update = dict(self.agent.run(state))
        if self.case == 2 and self.name == "write" and self.calls == 1:
            draft = update.get("draft")
            if draft and draft.claims:
                claim = draft.claims[0]
                defect = claim.model_copy(
                    update={"text": "An unlimited package is always cheaper."}
                )
                update["draft"] = draft.model_copy(update={"claims": [defect, *draft.claims[1:]]})
                self.fault["claim_id"] = claim.claim_id
        if self.case == 4 and self.name == "retrieve" and self.calls == 1:
            evidence = update.get("evidence", [])
            # Hide one represented facet, leaving other evidence so review can run.
            facet_ids = sorted({p.facet_id for p in evidence if p.facet_id})
            if len(facet_ids) >= 2:
                target = facet_ids[-1]
                removed = [p.chunk_id for p in evidence if p.facet_id == target]
                update["evidence"] = [p for p in evidence if p.chunk_id not in removed]
                self.fault.update({"facet_id": target, "removed_chunk_ids": removed})
        self.events.append({"node": self.name, "update": serial(update)})
        return update


def assess(case, result, events, fault):
    response = result["final_response"]
    route = [s.split(":", 1)[0] for s in result["trace"]]
    reviews = [e["update"]["verdict"] for e in events if e["node"] == "review"]
    if case in (3, 5):
        note = result.get("scope_note", "").lower()
        model_error = any(
            phrase in note for phrase in ("model service", "valid plan", "budget was reached")
        )
        ok = (
            response.status == "limited"
            and route == ["plan", "limitation"]
            and bool(response.limitations)
            and not model_error
        )
        return ok, "Verify the limitation correctly explains the scope rejection."
    if case == 1:
        covered = {c.facet_id for c in result["draft"].claims} if result.get("draft") else set()
        ok = (
            response.status == "released"
            and len(result["facets"]) == 3
            and all(f.facet_id in covered for f in result["facets"])
            and bool(response.citations)
        )
        return ok, "Audit all three required topics and citation support manually."
    if case == 2:
        flagged = bool(reviews) and any(
            i["issue_type"] == IssueType.OVERSTATED and i["claim_id"] == fault.get("claim_id")
            for i in reviews[0]["issues"]
        )
        ok = flagged and route.count("write") > 1 and response.status == "released"
        return ok, "Check the revised claim makes the comparison conditional on usage."
    target = fault.get("facet_id")
    first_draft = next((e["update"].get("draft") for e in events if e["node"] == "write"), None)
    target_claims = {
        c["claim_id"] for c in (first_draft or {}).get("claims", []) if c["facet_id"] == target
    }
    first_missing = (
        bool(reviews)
        and target in reviews[0]["missing_facets"]
        and any(
            i["issue_type"] == IssueType.MISSING_EVIDENCE
            and (i["claim_id"] == target or i["claim_id"] in target_claims)
            for i in reviews[0]["issues"]
        )
    )
    final_draft = result.get("draft")
    target_citations = {
        cid
        for c in (final_draft.claims if final_draft else [])
        if c.facet_id == target
        for cid in c.chunk_ids
    }
    recovered = (
        set(fault.get("removed_chunk_ids", []))
        & {c.chunk_id for c in response.citations}
        & target_citations
    )
    ok = (
        first_missing
        and route.count("retrieve") == 2
        and bool(recovered)
        and (response.status == "released")
    )
    return ok, "Verify the recovered citation supports the originally missing facet."


def reflection_metrics(result) -> ReflectionMetrics:
    """Reflection metrics for the final review of one run (docs/REFLECTION_METRICS.md)."""
    return compute_reflection_metrics(
        result.get("draft"),
        result.get("verdict"),
        result.get("facets") or [],
        result.get("revision_count", 0),
    )


def run_case(pipeline, case):
    events, fault = [], {}
    names = ("plan", "retrieve", "write", "review")
    keys = ("planner", "retriever", "writer", "reflector")
    agents = [
        ObservedAgent(pipeline[k], n, case, events, fault) for k, n in zip(keys, names, strict=True)
    ]
    start = time.perf_counter()
    result = run_detailed(QUESTIONS[case], *agents, pipeline["settings"], pipeline["version"])
    seconds = time.perf_counter() - start
    passed, manual = assess(case, result, events, fault)
    bounded = (
        result["model_calls"] <= 12
        and result["revision_count"] <= 2
        and (result["retrieval_count"] <= 1)
    )
    return {
        "case": case,
        "question": QUESTIONS[case],
        "structural_pass": bool(passed and bounded),
        "human_audit_required": manual,
        "seconds": round(seconds, 2),
        "latency_180s_met": seconds <= 180,
        "model_calls": result["model_calls"],
        "revision_count": result["revision_count"],
        "retrieval_count": result["retrieval_count"],
        "trace": result["trace"],
        "reflection_metrics": reflection_metrics(result).as_dict(),
        "fault_injection": fault,
        "response": serial(result["final_response"]),
        "facets": serial(result["facets"]),
        "evidence": serial(result["evidence"]),
        "draft": serial(result["draft"]),
        "verdict": serial(result["verdict"]),
        "events": events,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["tfidf", "chroma"], default="tfidf")
    parser.add_argument(
        "--case", type=int, choices=range(1, 6), nargs="+", default=list(range(1, 6))
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {
        "backend": args.backend,
        "model": os.getenv("MODEL_NAME", "qwen2.5:7b-instruct"),
        "cases": [],
    }
    with tempfile.TemporaryDirectory() as tmp:
        pipeline = build_pipeline(Path(tmp) / "cases.sqlite", search_backend=args.backend)
        result["snapshot"] = pipeline["version"].version_id
        for case in args.case:
            try:
                row = run_case(pipeline, case)
            except Exception as exc:
                row = {"case": case, "structural_pass": False, "error": str(exc)}
            result["cases"].append(row)
            args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            line = f"Case {case}: structural_pass={row['structural_pass']}"
            if "reflection_metrics" in row:
                m = row["reflection_metrics"]
                line += (
                    f" | claim support {m['claim_support_rate']:.2f}"
                    f", facet coverage {m['facet_coverage']:.2f}"
                    f", revisions {m['revisions_used']}"
                )
            print(line, flush=True)
        records = [
            ReflectionMetrics(**row["reflection_metrics"])
            for row in result["cases"]
            if "reflection_metrics" in row
        ]
        result["reflection_summary"] = aggregate_reflection_metrics(records)
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Reflection summary: {result['reflection_summary']}", flush=True)
    return 0 if all(row["structural_pass"] for row in result["cases"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
