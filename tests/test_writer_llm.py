import time

import pytest

from finsight.agents.writer import WriterAgent
from finsight.models import Draft, Facet, Passage


@pytest.mark.llm
def test_writer_with_real_model():
    state = {
        "question": ("What happens when I exceed my monthly transaction limit?"),
        "model_calls": 0,
        "revision_count": 0,
        "draft": None,
        "verdict": None,
        "facets": [
            Facet(
                facet_id="F1",
                description="Excess transaction fees",
                answerable=True,
            )
        ],
        "evidence": [
            Passage(
                chunk_id="test-001",
                version_id="test-version",
                heading_path="Chequing accounts > Fees",
                position=0,
                text=(
                    "Additional transaction fees may apply "
                    "when exceeding the monthly transaction limit."
                ),
                score=0.95,
                facet_id="F1",
            )
        ],
    }

    start = time.perf_counter()

    result = WriterAgent().run(state)

    elapsed = time.perf_counter() - start

    draft = result["draft"]

    assert isinstance(draft, Draft)
    assert draft.claims

    for claim in draft.claims:
        assert claim.facet_id == "F1"
        assert claim.chunk_ids
        assert set(claim.chunk_ids) <= {"test-001"}

    print("\nWRITER OUTPUT:")
    print(draft.model_dump_json(indent=2))

    print(f"\nLatency: {elapsed:.2f} seconds")
    print("Model calls:", result["model_calls"])
