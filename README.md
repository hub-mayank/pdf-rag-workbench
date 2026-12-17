# evidlens

**Every answer, backed by evidence.**

[Open the live app](https://evidlens.vercel.app/) · [Portfolio case study](https://www.mayankrajput.dev/work/evidlens/) · [Evaluation](docs/EVALUATION.md) · [Architecture](docs/ARCHITECTURE.md)

A student reading a placement notice might find one interview room on page three and a different one on page four. Picking the first passage could send them to the wrong room. evidlens lets students and early-career applicants compare both sources, check explicit requirements and track what to do next.

![A deadline answer beside its source page in the live application](docs/screenshots/evidence.png)

## Try it in a minute

1. Choose **Try sample document** to process the [fictional four-page notice](static/circular.pdf). No account or API key required. This follows the upload pipeline and computes embeddings live. Only model files and your current workspace are cached.
2. Open **Ask** and try “Are there conflicting instructions?” Click the page 3 and 4 references. Expand Page text to see the matched line highlighted.
3. Open **Eligibility** and compare a fictional 7.4 CGPA against the 7.5 minimum. Try “Is accommodation provided?” in Ask to see a missing-information response.
4. Mark a **Checklist** item, refresh and inspect the saved state. **Retrieval** shows candidate positions, reranked results and scores. Delete the file to start again.

[Upload screen](docs/screenshots/upload.png) · [Overview and conflicting passages](docs/screenshots/overview.png)

## Why this project exists

The [original PDF RAG Workbench](https://github.com/hub-mayank/pdf-rag-workbench/commit/c6227e7) implemented text extraction, overlapping chunks, sentence embeddings, Chroma, cross-encoder reranking, Gemini integration, CLI evaluation and a shared live/demo UI. That project predates this assignment upgrade.

For Assignment 8, [Unsiloed AI](https://www.unsiloed.ai/) inspired a focus on verifying extracted fields. [TechCrunch reported a $7.5 million seed round led by Felicis on 18 November 2026](https://techcrunch.com/2026/11/18/felicis-leads-7-5m-bet-on-unsiloed-ai-to-make-enterprise-documents-usable-by-ai-agents/). The original additions here turn a student notice into cited insights, explicit rule comparisons and preparation tasks. They also replace the global web workspace with isolated uploads and encrypted browser persistence. [Research, alternatives and licenses](docs/STARTUP_RESEARCH.md).

## How it works

```mermaid
flowchart TD
  UI[Browser UI] -->|PDF bytes| API[FastAPI and PDFium]
  API --> Rows[Normalized page passages]
  Rows --> ML[Quantized MiniLM via ONNX Runtime]
  Rows --> Facts[Overview and deterministic rules]
  ML -->|Vectors| UI
  Facts --> UI
  UI <-->|AES-GCM| DB[(IndexedDB)]
  UI -->|Question, pages, vectors| Q[Query encoder and cosine search]
  Q --> Rank[Hybrid reranking and evidence checks]
  Rank -->|Passage indices or refusal| UI
  UI -->|PDF and page number| View[PDFium preview]
  View -->|Page image| UI
  CLI[Local CLI] --> Chroma[(Chroma)]
  Chroma --> Cross[Cross-encoder]
  Cross --> Gen[Optional Gemini quote selection]
```

The hosted application runs live **extractive semantic search**. MiniLM turns the text and question into normalized vectors. A second pass ranks likely passages using wording and context cues. The answer quotes the source. It can flag recognized conflicting instructions or decline a weak match. Each question stands alone. Without model access, the UI labels keyword retrieval. There is no hosted generative model.

The local RAG path keeps [Chroma](https://github.com/chroma-core/chroma) ([Apache 2.0](https://github.com/chroma-core/chroma/blob/main/LICENSE)), sentence-transformers and a cross-encoder. Gemini can select an exact excerpt from the retrieved context. The CLI validates the returned index and quotation before attaching the page.

The frontend uses vanilla JavaScript, HTML and CSS with self-hosted Inter. The Python API is stateless. IndexedDB v1 stores an encrypted record for the current anonymous session with an expiry index, PDF bytes, extracted pages, embeddings, overview, history and task completion. The key stays in tab session storage. [Schema and trade-offs](docs/ARCHITECTURE.md).

## Run locally

Use Python 3.12 on a supported CPU platform. From the repository root:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python rag_engine/encoder.py
python main.py serve
```

Open [localhost](http://127.0.0.1:8000/). The encoder command fetches and verifies the [MiniLM files](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) once. Copy [.env.example](.env.example) to .env only for overrides. HOST, PORT, MAX_MB, MAX_PAGES and WEB_ENCODER configure serving. Only use HTTPS or localhost for Web Crypto.

For the optional full CLI, create a separate environment to keep the deployment dependencies small.

```sh
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements-cli.txt
python main.py ingest
python main.py eval --k 1
python main.py chat
```

Ingest replaces the local collection using the tracked **public** documents/sample.pdf. Never overwrite this tracked fixture with private material. Evaluation IDs refer to that fixture. EMBEDDING_MODEL and RERANKER_MODEL configure local models. Optional GEMINI_API_KEY and GEMINI_MODEL enable sending retrieved text and questions to Google. The default [Gemini 3.8 Flash model](https://ai.google.dev/gemini-api/docs/models) uses the [google-genai SDK](https://ai.google.dev/gemini-api/docs/libraries). Without credentials the CLI returns labeled excerpts. Live Gemini access was not tested.

## API

| Route | Contract |
|---|---|
| GET /api/health or /api/status | Readiness and configured limits |
| POST /api/documents | Raw application/pdf → pages, passages, vectors and overview |
| POST /api/documents/sample | Process the fictional circular |
| POST /api/ask | JSON with question, pages and vectors from ingestion → answer, source indices and ranks |
| POST /api/eligibility | JSON with pages and profile → comparisons with passage indices |
| POST /api/page/{page} | Raw PDF → one-based JPEG preview |

The old shared /api/ingest and /api/evaluate workflows have moved to explicit uploads and reproducible local evaluation. Reading, completing and deleting tasks are local database operations. There is no shared server document ID.

## Verification and deployment

Install requirements-test.txt, run `python -m pytest -q` and `PYTHONPATH=. python tests/benchmark.py`. On one fictional development document, 18/18 answerable questions matched expected page sets and fragments, and four absent or unrelated questions were declined. This is a regression result on familiar data. [Read the failure cases and reproduce browser checks](docs/EVALUATION.md).

Vercel serves static assets and FastAPI from this repository. [Deployment and cold-start notes](docs/DEPLOYMENT.md).

## Limits and next steps

- Use selectable-text PDFs up to 3 MB, 30 pages, 80,000 characters and 400 passages. Scans need OCR. Dense pages, wrapped tables and complex exceptions may be misread. Always verify the original.
- Uploads and page previews reach the server. Your browser keeps encrypted data until deletion or expiry cleanup. Open sessions expire after 24 hours. Closed sessions are cleaned on the next visit after expiry. Avoid sensitive files. A duplicated tab may inherit the session.
- The rule checker is advisory. Missing evidence may be a retrieval miss. Next steps include held-out evaluation, table-aware extraction, OCR and stronger distributed abuse controls.

## Author and credits

[Mayank Rajput](https://www.mayankrajput.dev/) · [GitHub](https://github.com/hub-mayank) · B.Tech CSE (AI/ML)

Individual project extending Mayank’s Workbench. OpenAI Codex assisted with research, implementation, design, evaluation, deployment and documentation. The campus circular and employer are fictional. No affiliation with Unsiloed AI.
