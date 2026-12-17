"""Stateless processing API. The browser owns the document database."""

import base64
import os
import threading
from collections import Counter
from io import BytesIO
from pathlib import Path
from time import monotonic

import numpy as np
import pypdfium2 as pdf
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from rag_engine.config import get_settings
from rag_engine.encoder import embed
from rag_engine.ingestion import PDFDocumentProcessor
from rag_engine.insights import (
    Answer,
    Overview,
    Passage,
    answer,
    compare,
    overview,
    passages,
)

cfg = get_settings()
ROOT = Path(__file__).parent
MAX_MB = int(os.getenv("MAX_MB", "3"))
MAX_PAGES = int(os.getenv("MAX_PAGES", "30"))
MAX_BYTES = MAX_MB * 1024**2
app = FastAPI(title="evidlens", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"))
pdf_lock = threading.Lock()
slots = threading.BoundedSemaphore(2)
counts = Counter()
window = 0


def error(code, msg):
    return JSONResponse({"detail": msg}, status_code=code)


@app.middleware("http")
async def limits(request: Request, call_next):
    global window
    if request.method == "POST":
        minute = int(monotonic() // 60)
        if window != minute:
            counts.clear()
            window = minute
        client = request.client.host if request.client else "anonymous"
        if os.getenv("VERCEL"):
            client = request.headers.get("x-real-ip", client)
        counts[client] += 1
        if counts[client] > 60 or len(counts) > 2000:
            return error(429, "Too many requests. Retry in a minute.")
        size = request.headers.get("content-length", "")
        if (
            not size.isdigit()
            or int(size) > max(MAX_BYTES, 1200000)
            or "transfer-encoding" in request.headers
        ):
            return error(413, "Body missing or too large.")
        if request.headers.get("sec-fetch-site") == "cross-site":
            return error(403, "Use the app on this site.")
        if not slots.acquire(blocking=False):
            return error(503, "Busy processing other files. Please retry shortly.")
    try:
        res = await call_next(request)
    finally:
        if request.method == "POST":
            slots.release()
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        }
    )
    return res


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return error(422, "Check the question and document data.")


@app.exception_handler(ValueError)
async def invalid_data(request, exc):
    return error(422, "Check the profile or try a shorter document.")


@app.exception_handler(Exception)
async def failed(request, exc):
    return error(500, "Processing failed. Try a smaller PDF or retry later.")


@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")


@app.get("/api/health")
@app.get("/api/status")
def status():
    return {
        "status": "ok",
        "max_mb": MAX_MB,
        "max_pages": MAX_PAGES,
        "encoder": os.getenv("WEB_ENCODER", "minilm"),
    }


def inspect_pdf(data, page=None):
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"PDF exceeds {MAX_MB} MB.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(415, "Choose a valid PDF file.")
    with pdf_lock:
        try:
            with pdf.PdfDocument(data) as doc:
                if len(doc) > MAX_PAGES:
                    raise HTTPException(413, f"Use up to {MAX_PAGES} pages.")
                if page is not None:
                    if not 1 <= page <= len(doc):
                        raise HTTPException(404, "Page unavailable.")
                    p = doc[page - 1]
                    buf = BytesIO()
                    p.render(scale=1150 / max(p.get_size())).to_pil().convert(
                        "RGB"
                    ).save(buf, format="JPEG", quality=86)
                    return Response(buf.getvalue(), media_type="image/jpeg")
                pages = []
                for p in doc:
                    tp = p.get_textpage()
                    if tp.count_chars() > 40000:
                        raise HTTPException(413, "Page too dense. Split this PDF.")
                    lines = []
                    for raw in tp.get_text_bounded().splitlines():
                        line = PDFDocumentProcessor.sanitize_text(raw)
                        if (
                            lines
                            and line[:1].islower()
                            and not lines[-1].endswith((".", "!", "?"))
                        ):
                            lines[-1] += " " + line
                        elif line:
                            lines.append(line)
                    pages.append("\n".join(lines))
                if not any(s.strip() for s in pages):
                    raise HTTPException(
                        422, "No selectable text. Run OCR on scanned pages first."
                    )
                if sum(map(len, pages)) > 80000:
                    raise HTTPException(
                        413, "Use a shorter PDF (80,000 characters maximum)."
                    )
                return pages
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                422,
                "Unlock this encrypted PDF first."
                if "password" in str(e).lower()
                else "Corrupt or unsupported PDF. Export it again.",
            ) from None


class Document(BaseModel):
    pages: list[str]
    rows: list[Passage]
    vectors: str
    overview: Overview
    mode: str


def index(data):
    pages = inspect_pdf(data)
    rows = passages(pages)
    vec = embed([s.text for s in rows])
    return Document(
        pages=pages,
        rows=rows,
        vectors=base64.b64encode(vec.astype("<f4").tobytes()).decode()
        if vec is not None
        else "",
        overview=overview(rows, vec),
        mode="MiniLM · extractive" if vec is not None else "Keyword retrieval only",
    )


@app.post("/api/documents/sample")
def sample() -> Document:
    return index((ROOT / "static/circular.pdf").read_bytes())


async def upload(req):
    if req.headers.get("content-type") != "application/pdf":
        raise HTTPException(415, "Send a PDF.")
    return await req.body()


@app.post("/api/documents")
async def ingest(request: Request) -> Document:
    return await run_in_threadpool(index, await upload(request))


@app.post("/api/page/{page}")
async def preview(request: Request, page: int):
    return await run_in_threadpool(inspect_pdf, await upload(request), page)


class Context(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    pages: list[str] = Field(min_length=1, max_length=MAX_PAGES)

    def rows(self):
        if sum(map(len, self.pages)) > 80000:
            raise ValueError()
        rows = passages(self.pages)
        if not rows:
            raise ValueError()
        return rows


class Query(Context):
    question: str = Field(min_length=1, max_length=360)
    vectors: str = Field(default="", max_length=820000)


@app.post("/api/ask")
def ask(item: Query) -> Answer:
    rows = item.rows()
    vec = None
    if item.vectors:
        vec = np.frombuffer(
            base64.b64decode(item.vectors, validate=True), dtype="<f4"
        ).reshape(len(rows), 384)
        if not np.isfinite(vec).all() or np.max(np.abs(vec)) > 1:
            raise ValueError()
    return answer(rows, vec, item.question)


class Profile(Context):
    profile: dict[str, str] = Field(max_length=8)


@app.post("/api/eligibility")
def check(item: Profile):
    return compare(overview(item.rows(), None).rules, item.profile)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=cfg.host, port=cfg.port)
