import os
from dataclasses import dataclass, field


@dataclass
class Settings:
    llm_base_url: str = "http://localhost:11434/v1"
    model_name: str = "qwen2.5:7b-instruct"
    max_revisions: int = 2
    max_retrievals: int = 1
    max_model_calls: int = 12
    k: int = 3
    max_evidence: int = 8
    # "chroma" (embeddings, ADR-010) or "tfidf" (baseline, ADR-004).
    search_backend: str = field(default_factory=lambda: os.getenv("SEARCH_BACKEND", "chroma"))
