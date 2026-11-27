from sentence_transformers import CrossEncoder

from .config import Settings
from .store import VectorIndex


class TwoStageRetriever:
    """Performs bi-encoder vector retrieval followed by cross-encoder reranking."""

    def __init__(self, index: VectorIndex | None = None, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.index = index or VectorIndex(self.settings)
        self._reranker: CrossEncoder | None = None

    @property
    def reranker(self) -> CrossEncoder:
        if self._reranker is None:
            self._reranker = CrossEncoder(self.settings.reranker_model)
        return self._reranker

    def retrieve(
        self, query: str, top_k: int | None = None, fetch_k: int | None = None
    ) -> tuple[list[dict], list[dict]]:
        k_final = top_k or self.settings.top_k
        k_fetch = fetch_k or self.settings.fetch_k

        candidates = self.index.search(query, top_k=k_fetch)
        if not candidates:
            return [], []

        pairs = [[query, item["text"]] for item in candidates]
        scores = self.reranker.predict(pairs)

        reranked = []
        for item, score in zip(candidates, scores):
            enriched = dict(item)
            enriched["rerank_score"] = float(score)
            reranked.append(enriched)

        reranked.sort(key=lambda x: x["rerank_score"], reverse=True)
        return candidates, reranked[:k_final]

