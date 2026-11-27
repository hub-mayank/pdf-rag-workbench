from google import genai

from .config import Settings
from .retriever import TwoStageRetriever

REFUSAL_TEXT = "I don't know. The answer is not in the document."


class GroundedResponder:
    """Generates document-grounded answers with Gemini using reranked context."""

    def __init__(
        self,
        retriever: TwoStageRetriever | None = None,
        settings: Settings | None = None,
    ):
        self.settings = settings or Settings()
        self.retriever = retriever or TwoStageRetriever(settings=self.settings)
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        api_key = self.settings.gemini_api_key
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is missing. Copy .env.example to .env and set your key."
            )
        if self._client is None:
            self._client = genai.Client(api_key=api_key)
        return self._client

    def answer(self, question: str) -> str:
        _, reranked = self.retriever.retrieve(question)
        return self.answer_from_chunks(question, reranked)

    def answer_from_chunks(self, question: str, chunks: list[dict]) -> str:
        if not chunks:
            return REFUSAL_TEXT

        best_score = chunks[0].get("rerank_score", -1.0)
        if best_score < self.settings.min_rerank_score:
            return REFUSAL_TEXT

        context = "\n\n".join(f"[Page {c['page']}] {c['text']}" for c in chunks)
        prompt = (
            "You are a document-based study tutor.\n"
            "Answer the question using ONLY the context provided below.\n"
            "If the context does not contain the answer, reply exactly:\n"
            f"{REFUSAL_TEXT}\n"
            "Do not use outside knowledge or invent facts.\n"
            "Keep the answer clear and concise.\n\n"
            f"CONTEXT:\n{context}\n\n"
            f"QUESTION:\n{question}\n\n"
            "ANSWER:\n"
        )

        response = self._get_client().models.generate_content(
            model=self.settings.gemini_model,
            contents=prompt,
        )
        text = getattr(response, "text", None)
        return text.strip() if text else "No text response was returned."

