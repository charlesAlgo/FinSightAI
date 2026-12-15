# Part E integration and release verification

Scope: follow-up to the supplied main snapshot `6661ad0a6b15e2be4d8f07713d9cd596962a38aa`.
The patch does not change frozen interfaces. The default search is ChromaDB embeddings (ADR-010);
TF-IDF is the baseline.
This work is prepared for team review; it is not evidence that release or submission happened.

## 1. Local verification (Windows PowerShell)

```powershell
conda activate finsight
python -m pip install -e ".[dev]"
python -m ruff check . --fix
python -m ruff format .
python -m ruff check .
python -m ruff format --check .
python -m pytest -v
```

Review formatter changes before staging. CI excludes real-model tests. Check `ollama list`;
start Ollama if needed and pull `qwen2.5:7b-instruct` if missing. Set the shell environment
variables `LLM_BASE_URL` and `MODEL_NAME` as appropriate. Do not commit `.env`.

```powershell
$env:LLM_BASE_URL = "http://localhost:11434/v1"
$env:MODEL_NAME = "qwen2.5:7b-instruct"
Remove-Item Env:FINSIGHT_FAKE -ErrorAction SilentlyContinue
$env:SEARCH_BACKEND = "chroma"
python -m streamlit run app/streamlit_app.py
```

Ask the comparison question, inspect citations and open Run trace. Ask the stock question;
verify that the trace stops at plan and limitation. For Chroma, stop Streamlit, set
ChromaDB is the default retrieval backend. The embedding model must
be downloaded once during setup using:

python -m finsight.tools.chroma_search --download

During application execution, the embedding model is loaded locally.
To compare against the TF-IDF baseline, set
`$env:SEARCH_BACKEND = "tfidf"` and restart the application.

## 2. Run the real-model integration cases

```powershell
python -m eval.run_cases --backend tfidf --output eval/cases-local.json
python -m eval.run_cases --backend tfidf --output eval/repeat-local.json
```

If the team selects Chroma, repeat both commands with `--backend chroma` and distinct output
names ending `-local.json`. Case 2 and Case 4 deliberately inject faults into the test run,
not the production path. Case 4 must show a second retrieval and a citation to a removed
chunk; a different valid recovered chunk requires human assessment. Review the actual
claims and evidence with Role D; `structural_pass` does not establish semantic correctness.
Record each case's route, model calls, time, manual pass/fail, and blockers in EVALUATION.md.
Compare evidence IDs across repeat runs. Don't mark results passed just because the script ran.

## 3. Recall@3 and full evaluation

```powershell
python eval/run_eval.py --suite retrieval --no-rewrite > eval/baseline-local.md   # no model needed
python eval/run_eval.py --suite retrieval > eval/retrieval-local.md               # needs Ollama
```

`run_eval.py` scores both backends (TF-IDF and ChromaDB) in one run and prints Markdown. It
accepts only `--suite` and `--no-rewrite`; see [EVALUATION.md](EVALUATION.md#3-running-the-evaluation).

Role B reviews draft labels, the Recall@3 ceiling and the actual scores. Role D supplies
and evaluates ten seeded defective drafts, checks groundedness and facet coverage, and
records NFR outcomes. Role C verifies latency, model and Colab measurements. Preserve
real results including failures. The local JSON reports contain only built-in test questions;
inspect them before sharing. Do not save real analyst questions or drafts.

## 4. Integration and releases (team lead approval required)

- Fetch and check the latest `main`, run CI tests and real-model cases, and post blockers
  with the commit SHA and date. Do not retrospectively claim evening checks happened.
- Update all six Role E documents to match the selected engine and actual outcomes;
  update EVALUATION.md and NFR.md with the owners. Review outstanding ROADMAP boxes.
- Open/merge the follow-up PR after required reviews, then check CI on main.
- Check `git ls-remote --tags origin` and `gh release list`. If a tag already exists,
  inspect it; do not overwrite or move it. If the scheduled freeze was missed, record
  the actual freeze time. After approval, create missing tags on the correct reviewed
  commit, not an arbitrary working branch. A release candidate is not the final release.
- Rehearse the demo: Case 1, scope rejection, trace, citation links, and recorded loop
  recovery result. Confirm with the integration lead that all deliverables are ready.
- The team submits through the course submission system; capture confirmation there.

## 5. Evidence checklist

| Requirement | Evidence needed |
| --- | --- |
| Streamlit answer, citations, trace | Screenshots and tests of actual UI |
| Case 4 | Real-model review identifies missing evidence, second retrieval, supported recovered citation |
| Case 5 | Planner rejection, plan-to-limitation trace, scope explanation |
| All five cases | JSON reports plus human audit and results table |
| Recall@3 | Reviewed labels, baseline and rewritten scores, backend comparison |
| M4 | Full evaluation, final docs, approvals, rehearsal |
| Releases | Remote tag SHAs, main CI, submission confirmation |

## Final Post-Merge Integration Verification — December 13, 2026

The Part E integration branch successfully incorporated PR #18 and PR #21, including offline ChromaDB embedding search, deterministic passage ranking, centralized backend configuration and the expanded retrieval evaluation suite.

**Environment**
- Python 3.11.17
- Qwen2.5-7B-Instruct through Ollama
- ChromaDB with all-MiniLM-L6-v2 embeddings
- SQLite knowledge base containing 138 FCAC passages
- Streamlit user interface
- FCAC snapshot dated December 10, 2026

**Verification results**
- Automated regression tests: 105 passed, 9 subtests passed, 3 deselected.
- Independent real-model Reflection tests: 2 passed.
- End-to-end real-model integration cases: 5 of 5 structural checks passed.
- Average integration execution time: 30.18 seconds.
- Maximum observed execution time: 55.29 seconds.
- Maximum observed model calls: 9 of 12.
- Normal Streamlit research workflow: verified, with a response time of 33.1 seconds.

**Retrieval evaluation**

| Backend | Without rewriting | With rewriting |
| --- | --- | --- |
| TF-IDF | 0.23 | 0.59 |
| ChromaDB | 0.30 | 0.60 |

The evaluation uses 10 questions and 26 facets. Results remain provisional because the relevance labels are still in draft status.

**Outstanding limitations**

The NFR-02 Recall@3 target of 0.80 was not achieved. ChromaDB with query rewriting achieved 0.60. Further retrieval optimization and relevance-label review are recommended.

The Reflection Agent demonstrated successful detection and correction of an overstated claim, but occasional false rejection of supported claims remains a potential limitation.

**Conclusion**

The merged prototype successfully demonstrates planning, retrieval-augmented generation, evidence-based writing, reflection, conditional routing, revision, missing-evidence recovery and scope limitation. Final release remains subject to independent pull request review and team approval.