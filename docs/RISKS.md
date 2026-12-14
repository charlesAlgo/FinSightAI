# Risks and mitigations

**Owner:** Role E · **Source:** design document v2.0, section 17

Review this list at each evening integration check. If a risk happens, open an issue, label it with the owner's role, and link it here.

| Risk | Impact | Mitigation | Owner |
| --- | --- | --- | --- |
| The model is too slow or does not fit in GPU memory | Slow demo; failed latency target | 4-bit model; shorter context; Colab backup; measure on Day 1 | C |
| LangGraph learning curve | Integration slips | Skeleton graph with stubs on Day 1; keep the graph to 6 nodes | E |
| The model returns invalid JSON | Runs fail | Ollama JSON mode; Pydantic check; one repair retry; limitation fallback | C |
| Three-day schedule | Unfinished features | Milestone exit criteria; [cut list](ROADMAP.md#cut-list) | E |
| Merge conflicts in shared files | Lost time | Freeze `models.py` and `state.py` at M1; small pull requests | E |
| The reviewer agrees with the writer's mistakes | Unsupported claims released | Separate prompt; temperature 0; seeded defective drafts; human audit | D |
| Colab GPU unavailable | Evaluation delayed | Run evaluation on the laptop; Colab is only a backup | B |

## Integration follow-up risks

| Risk | Mitigation |
| --- | --- |
| Chroma embedding model requires a first-use download | Prepare/cache before testing, keep TF-IDF as offline fallback, verify network isolation for real enquiries. |
| Retrieval metric target may exceed the Recall@3 ceiling for broad labels | Role B reviews annotations and metric definition; record actual recall without claiming a pass. |
| Real model misses evidence or exceeds latency | Save the synthetic case trace, record failure and limitations, coordinate fixes before release. |
