# Cost

**Owner:** Nicholas Gacia (Role C) · **Source:** design document v2.0, section 11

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

> These are **planning estimates**. Nicholas (Role C) measures real numbers on Day 1 and replaces them.

| Step | Calls | Input tokens (est.) | Output tokens (est.) | Measured |
| --- | --- | --- | --- | --- |
| Planner | 1 | ~500 | ~150 | _TBD_ |
| Retrieval (rewrite + relevance) | 2 | ~2,000 | ~250 | _TBD_ |
| Writer | 1 | ~2,500 | ~500 | _TBD_ |
| Reflection | 1 | ~3,000 | ~300 | _TBD_ |
| **Normal run total** | **5** | **~8,000** | **~1,200** | _TBD_ |
| **Worst case** (1 extra retrieval, 2 revisions) | **11** | **~20,000** | **~3,000** | _TBD_ |

The hard budget is 12 model calls per run (`Settings.max_model_calls`).

## 3. Hardware and time per run

| Hardware | Memory needed | Expected time per normal run | Measured |
| --- | --- | --- | --- |
| Laptop, NVIDIA GPU with 8 GB or more | About 6 GB of GPU memory for the 4-bit model with an 8k context | Roughly 30 to 60 seconds | _TBD_ |
| Laptop GPU with 6 GB | Tight; use a shorter context | Roughly 45 to 90 seconds | _TBD_ |
| Colab free tier (T4, 16 GB) | Fits comfortably | Roughly 40 to 80 seconds | _TBD_ |

The latency targets are in [NFR.md](NFR.md) (NFR-04: a normal run takes 60 s or less on the GPU laptop, and any run 180 s or less).

## 4. Team time

The build window is three working days (10 to 12 December) plus one day for testing and documentation. With five people, that is about **15 person-days of building**. The plan in [ROADMAP.md](ROADMAP.md) gives each role about three days of building and one day of testing and writing.
