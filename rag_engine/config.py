import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Centralized configuration for the RAG pipeline and web server."""

    pdf_path: Path = Path("documents/sample.pdf")
    pages_path: Path = Path("data/pages.json")
    cleaned_path: Path = Path("data/cleaned.json")
    chunks_path: Path = Path("data/chunks.json")
    chroma_dir: Path = Path("./chroma_db")
    collection_name: str = "rag_documents"

    chunk_size: int = 500
    chunk_overlap: int = 100

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    gemini_model: str = "gemini-3.8-flash"

    fetch_k: int = 10
    top_k: int = 5
    min_rerank_score: float = 0.0

    host: str = "127.0.0.1"
    port: int = 8000

    @property
    def gemini_api_key(self) -> str:
        load_dotenv(override=False)
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if key == "put_your_gemini_api_key_here":
            return ""
        return key


def get_settings() -> Settings:
    load_dotenv(override=False)
    return Settings(
        host=os.getenv("HOST", Settings.host),
        port=int(os.getenv("PORT", Settings.port)),
        embedding_model=os.getenv("EMBEDDING_MODEL", Settings.embedding_model),
        reranker_model=os.getenv("RERANKER_MODEL", Settings.reranker_model),
        gemini_model=os.getenv("GEMINI_MODEL", Settings.gemini_model),
    )
