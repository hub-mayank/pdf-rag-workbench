# PDF RAG Workbench (Modular `rag_engine` + FastAPI)

A modular PDF Retrieval-Augmented Generation (RAG) system built around a dedicated `rag_engine` package, a unified CLI (`main.py`), and a FastAPI web workbench (`server.py` + `static/index.html`).

## Architecture

- `rag_engine/config.py`: Centralized `Settings` dataclass (paths, chunking parameters, model names, thresholds, server host/port).
- `rag_engine/ingestion.py`: `PDFDocumentProcessor` for PyPDF text extraction, control-char/whitespace sanitization, and overlapping character chunking (`500` chars / `100` overlap).
- `rag_engine/store.py`: `VectorIndex` wrapping lazy-loaded `sentence-transformers/all-MiniLM-L6-v2` embeddings and persistent ChromaDB (`cosine` HNSW).
- `rag_engine/retriever.py`: `TwoStageRetriever` combining bi-encoder vector search with `cross-encoder/ms-marco-MiniLM-L-6-v2` reranking.
- `rag_engine/generator.py`: `GroundedResponder` querying `gemini-3.8-flash` with strict context-only prompting and score-threshold refusal (`min_rerank_score = 0.0`).
- `rag_engine/metrics.py`: `hit_rate_at_k` and `RetrievalEvaluator` for `Hit Rate@K` benchmarking.
- `main.py`: Unified CLI (`ingest`, `chat`, `eval`, `serve`).
- `server.py` & `static/index.html`: FastAPI web workbench with Live/Demo modes, chunk filtering, rank-delta comparison, collapsible panels, and evaluation table.

## 1. Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

1. Place a text-based PDF at `documents/sample.pdf`.
2. Copy `.env.example` to `.env` and add your `GEMINI_API_KEY` from https://aistudio.google.com/apikey.

## 2. Usage

### CLI (`main.py`)
```bash
python3 main.py ingest   # Extract, clean, chunk, and index documents/sample.pdf
python3 main.py chat     # Start interactive CLI chatbot
python3 main.py eval     # Run Hit Rate@5 evaluation (optional: --k 5)
python3 main.py serve    # Start the FastAPI web workbench
```

### Web Workbench
Run `python3 main.py serve` (or `python3 server.py`) and open `http://127.0.0.1:8000` in your browser.
