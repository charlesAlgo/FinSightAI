"""Canned responses for building and demoing the UI without Ollama.

These are REAL FinalResponse/Citation objects from finsight.models, so if
anyone changes the contract, this file breaks at import time instead of
the UI breaking silently during the demo.

Use it with:  FINSIGHT_FAKE=1 streamlit run app/streamlit_app.py
"""

import time

from finsight.models import Citation, FinalResponse

FCAC_URL = (
    "https://www.canada.ca/en/financial-consumer-agency/services/banking/"
    "bank-accounts/chequing-accounts.html"
)
SNAPSHOT = "2026-12-09"


def fake_run(question: str) -> FinalResponse:
    time.sleep(1)  # real runs take 30-60 s
    q = question.lower()

    if "stock" in q or "today" in q or "exact" in q:
        return FinalResponse(
            status="limited",
            answer_text="",
            citations=[],
            limitations=[
                "The source is one FCAC article. It does not contain current prices "
                "at named banks or investment advice."
            ],
        )

    return FinalResponse(
        status="released",
        answer_text=(
            "Estimate how many transactions you make each month.\n\n"
            "Check which services each package includes.\n\n"
            "Find out what you are charged for going over the package limit."
        ),
        citations=[
            Citation(
                chunk_id="fcac-0003",
                heading_path="Chequing accounts > Fees",
                source_url=FCAC_URL,
                snapshot_date=SNAPSHOT,
            ),
            Citation(
                chunk_id="fcac-0005",
                heading_path="Chequing accounts > Account packages",
                source_url=FCAC_URL,
                snapshot_date=SNAPSHOT,
            ),
        ],
        limitations=[],
    )
