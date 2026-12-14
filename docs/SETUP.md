# Setup

**Owner:** Role C · **Source:** design document v2.0, sections 9 and 11.2

FinSight AI runs on two kinds of machine with the same code: the **GPU laptop** (main machine for development and the demo) and **Google Colab** (backup GPU for evaluation). Only `LLM_BASE_URL` changes between them (NFR-12).

## 1. Requirements

| Item | Version or size |
| --- | --- |
| Python | 3.11 |
| Ollama | Any recent version with the OpenAI-compatible `/v1` endpoint |
| Model | `qwen2.5:7b-instruct` (4-bit, about 4.7 GB download) |
| GPU | NVIDIA with 8 GB or more recommended; 6 GB works with a shorter context |
| Git, GitHub access | Write access to `charlesAlgo/FinSightAI` |

| Hardware | Memory needed | Expected time per normal run |
| --- | --- | --- |
| Laptop, NVIDIA GPU with 8 GB or more | About 6 GB of GPU memory for the 4-bit model with an 8k context | Roughly 30 to 60 seconds |
| Laptop GPU with 6 GB | Tight; use a shorter context | Roughly 45 to 90 seconds |
| Colab free tier (T4, 16 GB) | Fits comfortably | Roughly 40 to 80 seconds |

## 2. Get the code

```bash
git clone https://github.com/charlesAlgo/FinSightAI.git
cd FinSightAI
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cp .env.example .env                 # Windows: copy .env.example .env
python -m finsight.tools.chroma_search --download   # embedding model, about 80 MB, once
```

The last line downloads the embedding model used by the default search (ADR-010) into `~/.cache/chroma/onnx_models/`. It is a setup step, like ingestion. During a run the model is only read from disk, and if it is missing the app stops with `EmbeddingModelMissing` rather than downloading it (NFR-06). To use the TF-IDF baseline instead, set `SEARCH_BACKEND=tfidf` in `.env`.

Check the install:

```bash
ruff check . && pytest
```

## 3. Model server on the laptop

1. Install Ollama from <https://ollama.com/download>.
2. Pull the model:
   ```bash
   ollama pull qwen2.5:7b-instruct
   ```
3. Make sure the server is running (the desktop app starts it, or run `ollama serve`), then test the OpenAI-compatible endpoint:
   ```bash
   curl http://localhost:11434/v1/chat/completions \
     -H "Content-Type: application/json" \
     -d '{"model": "qwen2.5:7b-instruct", "messages": [{"role": "user", "content": "Reply with {\"ok\": true}"}], "response_format": {"type": "json_object"}}'
   ```
4. In `.env`:
   ```
   LLM_BASE_URL=http://localhost:11434/v1
   MODEL_NAME=qwen2.5:7b-instruct
   SEARCH_BACKEND=chroma
   ```

**Context window.** The design assumes an 8k context. Ollama's default context window may be smaller. Role C sets it explicitly (for example with a Modelfile containing `PARAMETER num_ctx 8192`) and records the chosen value here.

## 4. Colab (backup GPU)

The notebook `notebooks/colab_ollama.ipynb` (Role C, M1) installs Ollama in a Colab GPU runtime, pulls the same model and runs the evaluation. Only `LLM_BASE_URL` changes.

- Use Colab for **test questions only**. Real analyst enquiries run only on the local machine (NFR-06).
- A GPU is not guaranteed on the free tier, and sessions time out. Keep the laptop as the primary machine.

_Role C: add the exact notebook steps once the notebook is merged._

## 5. Run the app

```bash
streamlit run app/streamlit_app.py
```

The first time, build the knowledge base from the FCAC snapshot (see [KNOWLEDGE_BASE.md](KNOWLEDGE_BASE.md)).

## 6. Run the tests

See [TESTING.md](TESTING.md). In short:

```bash
pytest                 # unit tests with FakeLLM (what CI runs)
pytest -m llm          # tests that need the real model running
```

## 7. Troubleshooting

## Local setup validation

The prototype was tested on Windows using Python 3.13.7 inside a virtual environment.

Ollama successfully served Qwen2.5-7B-Instruct through the local HTTP API. A JSON response was successfully generated and validated.

ChromaDB was installed and successfully indexed all 138 FCAC passages using its default all-MiniLM-L6-v2 embedding model.

The observed Ollama context window was 4096 tokens, below the planned 8192-token configuration.

### Colab backup

The notebook is located at `notebooks/colab_ollama.ipynb`. It provides steps for installing Ollama, downloading Qwen, installing project dependencies, checking the model endpoint and executing tests.

Colab is intended for test questions only. GPU availability and complete notebook execution require separate verification.