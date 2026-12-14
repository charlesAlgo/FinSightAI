# Non-functional requirements

**Owner:** Role D · **Source:** design document v2.0, section 12

Each requirement has a target and a way to check it. Role D records the results on Day 4 (Sunday 13 December) in the **Result** column.

| ID | Category | Requirement and target | How we check it | Result |
| --- | --- | --- | --- | --- |
| NFR-01 | Groundedness | 100% of factual claims in a released answer cite a passage that supports them | Manual audit of every released answer in the test set | _TBD_ |
| NFR-02 | Retrieval quality | Average Recall@3 per facet of 0.80 or higher | `eval/run_eval.py` against labelled chunks | **Not met: 0.59** with the default setup (embeddings with query rewriting). TF-IDF with rewriting: 0.49. Without rewriting: 0.28 (embeddings), 0.21 (TF-IDF). Run on 13 Dec 2026 over 10 questions and 26 facets with the reviewed labels in `eval/labels.json`. Rewrites vary slightly between Ollama sessions (0.59 to 0.61 seen). See [EVALUATION.md](EVALUATION.md#retrieval) |
| NFR-03 | Reviewer reliability | The reviewer approves no more than 1 of 10 seeded defective drafts | `eval/defective_drafts.json` | _TBD_ |
| NFR-04 | Latency | Normal run: 60 s or less on the GPU laptop. Any run: 180 s or less | Timer in the run trace | _TBD_ |
| NFR-05 | Bounded execution | At most 2 revisions, 1 extra retrieval and 12 model calls. Every run ends in release or limitation | Router unit tests; counters in the trace | _TBD_ |
| NFR-06 | Privacy | Real enquiries run only on the local machine. No question is written to disk. No external API calls during a run | Code review; `InMemorySaver` only; Colab used for test questions only | _TBD_ |
| NFR-07 | Reproducibility | The same question and snapshot give the same evidence. The Planner and reviewer use temperature 0 | Run each test case twice and compare | _TBD_ |
| NFR-08 | Traceability | Every claim shows its chunk ID, heading path, source link and snapshot date | UI check on all test cases | _TBD_ |
| NFR-09 | Robustness | Invalid model JSON gets one repair retry, then a limitation. The UI never crashes | Unit tests with a fake LLM that returns broken JSON | _TBD_ |
| NFR-10 | Transparency | Answers are labelled as general information, not financial advice. Limitations say what is missing and why | UI check; Case 3 and Case 5 | _TBD_ |
| NFR-11 | Maintainability | One module per agent; typed interfaces; every module has unit tests; CI passes on `main` | GitHub Actions status | _TBD_ |
| NFR-12 | Portability | Runs on the GPU laptop and in Colab by changing only `LLM_BASE_URL` | Run Case 1 in both places | _TBD_ |

## Reviewer checklist

When reviewing a pull request, check these, because CI cannot:

- **NFR-06:** no network calls other than to `LLM_BASE_URL`; no question, draft or verdict written to a file or log on disk.
- **NFR-07:** the Planner and Reflection agents use temperature 0; search tie-breaks by chunk ID.
- **NFR-10:** user-facing text keeps the "general information, not financial advice" label.
