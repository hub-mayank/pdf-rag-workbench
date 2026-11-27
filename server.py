import importlib.util
import math
import re
from collections import Counter
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from rag_engine.config import get_settings
from rag_engine.ingestion import PDFDocumentProcessor
from rag_engine.metrics import DEFAULT_EVAL_SET, RetrievalEvaluator

app = FastAPI(title="PDF RAG Workbench")
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

DEMO_PAGES = [
    {
        "page": 1,
        "text": (
            "Artificial intelligence (AI) is the simulation of human intelligence "
            "processes by computer systems. These processes include learning, "
            "reasoning, problem-solving, perception, and language understanding. "
            "Modern AI systems are widely used in healthcare, finance, robotics, "
            "and education."
        ),
    },
    {
        "page": 2,
        "text": (
            "Machine learning (ML) is a subset of artificial intelligence that "
            "enables systems to learn patterns from data without being explicitly "
            "programmed. Common paradigms include supervised learning, unsupervised "
            "learning, and reinforcement learning. Vector databases store embeddings "
            "to support fast semantic similarity search."
        ),
    },
    {
        "page": 3,
        "text": (
            "Deep learning is a specialized branch of machine learning based on "
            "artificial neural networks with multiple layers. Cross-encoder models "
            "score query-document pairs jointly for high-precision reranking, while "
            "Retrieval-Augmented Generation (RAG) grounds LLM answers in retrieved "
            "document chunks."
        ),
    },
]

WORKSPACE_STATE = {
    "mode": "demo",
    "pages": [],
    "cleaned_pages": [],
    "chunks": [],
}


class AskPayload(BaseModel):
    question: str
    top_k: int = 5
    fetch_k: int = 10


class EvalPayload(BaseModel):
    k: int = 5
    dataset: list[dict] | None = None


class _DemoRetriever:
    """Lightweight in-memory retriever used when demo mode is active."""

    def __init__(self, chunks: list[dict]):
        self.chunks = chunks

    @staticmethod
    def _tokens(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    @classmethod
    def _cosine(cls, q_tokens: list[str], d_tokens: list[str]) -> float:
        if not q_tokens or not d_tokens:
            return 0.0
        qc, dc = Counter(q_tokens), Counter(d_tokens)
        dot = sum(qc[t] * dc[t] for t in set(qc) & set(dc))
        norm = math.sqrt(sum(v * v for v in qc.values())) * math.sqrt(
            sum(v * v for v in dc.values())
        )
        return dot / norm if norm else 0.0

    def retrieve(
        self, query: str, top_k: int = 5, fetch_k: int = 10
    ) -> tuple[list[dict], list[dict]]:
        q_tokens = self._tokens(query)
        q_clean = " ".join(q_tokens)
        scored = []
        for chunk in self.chunks:
            d_tokens = self._tokens(chunk["text"])
            sim = self._cosine(q_tokens, d_tokens)
            phrase_boost = 0.35 if q_clean and q_clean in " ".join(d_tokens) else 0.0
            overlap = len(set(q_tokens) & set(d_tokens)) / max(len(set(q_tokens)), 1)
            rerank_score = round(sim * 2.5 + overlap * 1.5 + phrase_boost - 0.15, 4)
            scored.append(
                {
                    "id": chunk["id"],
                    "page": chunk["page"],
                    "text": chunk["text"],
                    "distance": round(1.0 - sim, 4),
                    "rerank_score": rerank_score,
                }
            )
        candidates = sorted(scored, key=lambda x: x["distance"])[:fetch_k]
        reranked = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)[
            :top_k
        ]
        return candidates, reranked


def _has_embeddings_pkg() -> bool:
    return importlib.util.find_spec("sentence_transformers") is not None


@app.get("/")
def serve_ui():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/status")
def status():
    settings = get_settings()
    pdf_exists = settings.pdf_path.exists()
    st_ready = _has_embeddings_pkg()
    return {
        "pdf_exists": pdf_exists,
        "api_key_set": bool(settings.gemini_api_key),
        "sentence_transformers_installed": st_ready,
        "live_ready": pdf_exists and st_ready,
        "active_mode": WORKSPACE_STATE["mode"],
        "pages_count": len(WORKSPACE_STATE["pages"]),
        "chunks_count": len(WORKSPACE_STATE["chunks"]),
        "default_dataset": DEFAULT_EVAL_SET,
    }


@app.post("/api/ingest")
def ingest(use_demo: bool = True):
    settings = get_settings()
    processor = PDFDocumentProcessor(settings)
    pdf_exists = settings.pdf_path.exists()
    st_ready = _has_embeddings_pkg()

    if not use_demo and pdf_exists:
        pages, cleaned, chunks = processor.run_all()
        if st_ready:
            from rag_engine.store import VectorIndex

            VectorIndex(settings).rebuild(chunks)
            WORKSPACE_STATE["mode"] = "live"
        else:
            WORKSPACE_STATE["mode"] = "demo"
    else:
        pages = DEMO_PAGES
        cleaned = [
            {"page": p["page"], "text": processor.sanitize_text(p["text"])}
            for p in pages
        ]
        chunks = processor.build_chunks(cleaned)
        WORKSPACE_STATE["mode"] = "demo"

    WORKSPACE_STATE["pages"] = pages
    WORKSPACE_STATE["cleaned_pages"] = cleaned
    WORKSPACE_STATE["chunks"] = chunks

    return {
        "mode": WORKSPACE_STATE["mode"],
        "pages": pages,
        "cleaned_pages": cleaned,
        "chunks": chunks,
    }


@app.post("/api/ask")
def ask(payload: AskPayload):
    settings = get_settings()
    if not WORKSPACE_STATE["chunks"]:
        ingest(use_demo=not settings.pdf_path.exists())

    if WORKSPACE_STATE["mode"] == "live" and _has_embeddings_pkg():
        from rag_engine.generator import GroundedResponder, REFUSAL_TEXT
        from rag_engine.retriever import TwoStageRetriever

        retriever = TwoStageRetriever(settings=settings)
        candidates, reranked = retriever.retrieve(
            payload.question, top_k=payload.top_k, fetch_k=payload.fetch_k
        )
        best_score = reranked[0]["rerank_score"] if reranked else -1.0

        if not reranked or best_score < settings.min_rerank_score:
            answer = REFUSAL_TEXT
        elif settings.gemini_api_key:
            responder = GroundedResponder(retriever=retriever, settings=settings)
            try:
                answer = responder.answer_from_chunks(payload.question, reranked)
            except Exception as exc:
                top = reranked[0]
                err_str = str(exc)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    reason = "Gemini API daily quota reached"
                elif "503" in err_str or "UNAVAILABLE" in err_str:
                    reason = "Gemini API is temporarily busy (503)"
                else:
                    reason = "Gemini API unavailable"
                answer = (
                    f"{reason} — showing top grounded chunk from Page {top['page']} ({top['id']}):\n\n"
                    f"{top['text']}"
                )
        else:
            top = reranked[0]
            answer = (
                f"Gemini API key not set in .env — showing top grounded chunk from Page {top['page']} ({top['id']}):\n\n"
                f"{top['text']}"
            )

        return {
            "mode": "live",
            "question": payload.question,
            "best_score": best_score,
            "vector_candidates": candidates,
            "reranked": reranked,
            "answer": answer,
        }

    candidates, reranked = _DemoRetriever(WORKSPACE_STATE["chunks"]).retrieve(
        payload.question, top_k=payload.top_k, fetch_k=payload.fetch_k
    )
    best_score = reranked[0]["rerank_score"] if reranked else -1.0
    if not reranked or best_score <= 0.0:
        answer = "I don't know. The answer is not in the document."
    else:
        top = reranked[0]
        answer = f"[Grounded on Page {top['page']} ({top['id']})]: {top['text']}"

    return {
        "mode": "demo",
        "question": payload.question,
        "best_score": best_score,
        "vector_candidates": candidates,
        "reranked": reranked,
        "answer": answer,
    }


@app.post("/api/evaluate")
def evaluate(payload: EvalPayload):
    settings = get_settings()
    if not WORKSPACE_STATE["chunks"]:
        ingest(use_demo=not settings.pdf_path.exists())

    evaluator = RetrievalEvaluator(settings)
    if WORKSPACE_STATE["mode"] == "live" and _has_embeddings_pkg():
        return evaluator.evaluate(dataset=payload.dataset, k=payload.k)

    demo_retriever = _DemoRetriever(WORKSPACE_STATE["chunks"])
    return evaluator.evaluate(
        dataset=payload.dataset, k=payload.k, retriever=demo_retriever
    )


if __name__ == "__main__":
    import uvicorn

    cfg = get_settings()
    uvicorn.run(app, host=cfg.host, port=cfg.port)

