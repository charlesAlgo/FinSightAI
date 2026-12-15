# Cost

**Owner:** Role C · **Source:** design document v2.0, section 11

## 1. Money

The system can be built and run at no cost. Every component is open source and runs on hardware the team already has.

| Item | Cost | Notes |
| --- | --- | --- |
| Qwen2.5-7B-Instruct | $0 | Open weights, run locally |
| LangGraph, Streamlit, scikit-learn, Ollama, SQLite | $0 | Open-source software |
| GPU laptop | $0 (already owned) | Main machine for development and the demo |
| Google Colab (free tier) | $0 | Backup GPU for evaluation runs. A GPU is not guaranteed, and sessions time out |
| GitHub (free plan) | $0 | Repository, pull requests, Actions minutes for CI |
| Paid model API (not used) | Avoided | Would send analyst enquiries to a third party, which breaks the privacy goal |

## 2. Compute per question

> The estimates are from the design. The **Measured** column is from 7 runs of Case 1 on 13 December 2026 (Qwen2.5-7B-Instruct through Ollama, RTX 4070 Ti SUPER). Token counts come from Ollama's `usage` field and were identical in every run. Times are medians.

| Step | Calls | Input tokens (est.) | Output tokens (est.) | Measured |
| --- | --- | --- | --- | --- |
| Planner | 1 | ~500 | ~150 | 508 in, 181 out, 7 s. With the topic list added to the prompt on 13 December: 874 in |
| Retrieval (rewrite + relevance) | 2 | ~2,000 | ~250 | 1,749 in (371 + 1,378), 452 out, 16 s |
| Writer | 1 | ~2,500 | ~500 | 1,030 in, 374 out, 12 s |
| Reflection | 1 | ~3,000 | ~300 | 1,443 in, 185 out, 7 s |
| **Normal run total** | **5** | **~8,000** | **~1,200** | **4,730 in, 1,192 out, 42 s** |
| **Worst case** (1 extra retrieval, 2 revisions) | **11** | **~20,000** | **~3,000** | Not seen. Case 1 with 2 revisions and no extra retrieval: **9 calls, 9,614 in, 1,958 out, 71 s** |

The hard budget is 12 model calls per run (`Settings.max_model_calls`). Input tokens came in at about 60% of the estimate and output tokens matched it. The largest single prompt was 1,443 tokens, so the 4,096-token context window is enough (see [SETUP.md](SETUP.md#3-model-server-on-the-laptop)).

## 3. Hardware and time per run

| Hardware | Memory needed | Expected time per normal run | Measured |
| --- | --- | --- | --- |
| Laptop, NVIDIA GPU with 8 GB or more | About 6 GB of GPU memory for the 4-bit model with an 8k context | Roughly 30 to 60 seconds | Not measured: no 8 GB laptop was used for the final runs |
| Laptop GPU with 6 GB | Tight; use a shorter context | Roughly 45 to 90 seconds | RTX 4050 laptop (6 GB), 14 December 2026, commit `258b8bc` (#33): Case 1 (5 calls) 57.9 and 62.5 s, Case 4 68.6 to 71.5 s, Case 2 102.8 to 104.1 s |
| Colab free tier (T4, 16 GB) | Fits comfortably | Roughly 40 to 80 seconds | Not measured: the NFR-12 Colab check was dropped on 13 December 2026 |
| Desktop, RTX 4070 Ti SUPER (16 GB), measured 13 December 2026 | 4.9 GB, 100% on the GPU, 4,096-token context | — | Normal run (5 calls, measured as Case 1 up to its first verdict): 42 s. Case 1 with 2 revisions (9 calls): 70 to 73 s over 7 runs. Case 5 (1 call): 4 s |

The latency targets are in [NFR.md](NFR.md) (NFR-04: a normal run takes 60 s or less on the GPU laptop, and any run 180 s or less).

## 4. Team time

The build window is three working days (10 to 12 December) plus one day for testing and documentation. With five people, that is about **15 person-days of building**. The plan in [ROADMAP.md](ROADMAP.md) gives each role about three days of building and one day of testing and writing.



## 5. Observed performance — Role C

Testing was performed on an NVIDIA RTX 3050 laptop with 4 GB VRAM and 16 GB system RAM.

| Measurement | Observed result |
| --- | --- |
| Model | Qwen2.5-7B-Instruct |
| Model memory footprint | 5.1 GB |
| CPU/GPU distribution | 55% CPU / 45% GPU |
| Context window | 4096 tokens |
| Writer generation latency | 24.33 seconds |
| Writer model calls | 1 |
| Full ChromaDB workflow latency | 345.90 seconds |
| Automated test suite | 66 passed in 16.76 seconds |
| Additional subtests | 9 passed |
| Real-model Writer test | 1 passed |
| Indexed FCAC passages | 138 |

The full workflow exceeded the planned latency target of 180 seconds and returned a limited response due to missing evidence for one facet.

The hardware configuration required partial CPU inference. Individual agent token counts and Colab performance have not been measured.