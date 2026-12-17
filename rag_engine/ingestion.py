import json
import re
from pathlib import Path
from pypdf import PdfReader

from .config import Settings


class PDFDocumentProcessor:
    """Handles PDF extraction, text sanitization, and overlapping chunking."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()

    @staticmethod
    def sanitize_text(text: str) -> str:
        """Remove control characters and normalize repeated whitespace."""
        cleaned = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", text)
        return re.sub(r"\s+", " ", cleaned).strip()

    def extract_pages(self, pdf_path: Path | None = None) -> list[dict]:
        source = pdf_path or self.settings.pdf_path
        if not source.exists():
            raise FileNotFoundError(
                f"PDF not found at {source}. Place a text-based PDF there first."
            )

        reader = PdfReader(str(source))
        pages = [
            {"page": idx, "text": page.extract_text() or ""}
            for idx, page in enumerate(reader.pages, start=1)
        ]
        if not any(p["text"].strip() for p in pages):
            raise ValueError(
                "No selectable text extracted. Scanned PDFs require OCR first."
            )

        self._write_json(self.settings.pages_path, pages)
        return pages

    def clean_pages(self, pages: list[dict] | None = None) -> list[dict]:
        if pages is None:
            if not self.settings.pages_path.exists():
                raise FileNotFoundError("Pages file missing; run extraction first.")
            pages = json.loads(self.settings.pages_path.read_text(encoding="utf-8"))

        cleaned = [
            {"page": p["page"], "text": self.sanitize_text(p["text"])} for p in pages
        ]
        self._write_json(self.settings.cleaned_path, cleaned)
        return cleaned

    def build_chunks(
        self, cleaned_pages: list[dict] | None = None, *, persist=True
    ) -> list[dict]:
        size = self.settings.chunk_size
        overlap = self.settings.chunk_overlap
        if size <= 0:
            raise ValueError("chunk_size must be positive.")
        if overlap < 0 or overlap >= size:
            raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")

        if cleaned_pages is None:
            if not self.settings.cleaned_path.exists():
                raise FileNotFoundError("Cleaned file missing; run cleaning first.")
            cleaned_pages = json.loads(
                self.settings.cleaned_path.read_text(encoding="utf-8")
            )

        chunks = []
        step = size - overlap
        seq = 0
        for page in cleaned_pages:
            text = page["text"]
            for start in range(0, len(text), step):
                segment = text[start : start + size].strip()
                if segment:
                    chunks.append(
                        {"id": f"chunk_{seq}", "page": page["page"], "text": segment}
                    )
                    seq += 1

        if not chunks:
            raise ValueError("No chunks generated from the document.")

        if persist:
            self._write_json(self.settings.chunks_path, chunks)
        return chunks

    def run_all(
        self, pdf_path: Path | None = None
    ) -> tuple[list[dict], list[dict], list[dict]]:
        pages = self.extract_pages(pdf_path)
        cleaned = self.clean_pages(pages)
        chunks = self.build_chunks(cleaned)
        return pages, cleaned, chunks

    @staticmethod
    def _write_json(path: Path, payload: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
