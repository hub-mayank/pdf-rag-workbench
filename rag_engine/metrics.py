from .config import Settings

DEFAULT_EVAL_SET = [
    {"question": "What is artificial intelligence?", "relevant_ids": ["chunk_0"]},
    {"question": "What is machine learning?", "relevant_ids": ["chunk_1"]},
    {"question": "What is deep learning?", "relevant_ids": ["chunk_2"]},
]


def hit_rate_at_k(retrieved_ids: list[str], relevant_ids: list[str], k: int = 5) -> int:
    """
    Checks whether at least one relevant document
    appears in the top K retrieved documents.
    """
    top_k = retrieved_ids[:k]
    return int(any(doc_id in relevant_ids for doc_id in top_k))


class RetrievalEvaluator:
    """Runs Hit Rate@K benchmarks over an evaluation dataset."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()

    def evaluate(
        self,
        dataset: list[dict] | None = None,
        k: int = 5,
        retriever=None,
    ) -> dict:
        items = dataset if dataset is not None else DEFAULT_EVAL_SET
        if not items:
            return {"k": k, "total": 0, "hits": 0, "hit_rate": 0.0, "rows": []}

        if retriever is None:
            from .retriever import TwoStageRetriever

            retriever = TwoStageRetriever(settings=self.settings)

        rows = []
        hits = 0
        for item in items:
            question = item["question"]
            _, results = retriever.retrieve(question, top_k=k, fetch_k=self.settings.fetch_k)
            retrieved_ids = [r["id"] for r in results]

            if "relevant_ids" in item:
                relevant_ids = item["relevant_ids"]
            else:
                phrase = item.get("relevant_text", "").casefold()
                relevant_ids = [
                    r["id"] for r in results if phrase and phrase in r["text"].casefold()
                ]

            hit = hit_rate_at_k(retrieved_ids, relevant_ids, k=k)
            hits += hit
            rows.append(
                {
                    "question": question,
                    "retrieved_ids": retrieved_ids,
                    "relevant_ids": relevant_ids,
                    "hit": bool(hit),
                }
            )

        score = hits / len(items)
        return {
            "k": k,
            "total": len(items),
            "hits": hits,
            "hit_rate": round(score, 4),
            "rows": rows,
        }

