import json
import chromadb
from sentence_transformers import SentenceTransformer

from .config import Settings


class VectorIndex:
    """Manages sentence-transformer embeddings and persistent ChromaDB storage."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self._embedder: SentenceTransformer | None = None
        self._client = chromadb.PersistentClient(path=str(self.settings.chroma_dir))
        self._collection = self._client.get_or_create_collection(
            name=self.settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def embedder(self) -> SentenceTransformer:
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.settings.embedding_model)
        return self._embedder

    def encode(self, texts: list[str]):
        if not texts:
            return []
        return self.embedder.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

    def rebuild(self, chunks: list[dict] | None = None) -> int:
        if chunks is None:
            if not self.settings.chunks_path.exists():
                raise FileNotFoundError("Chunks file missing; run ingestion first.")
            chunks = json.loads(self.settings.chunks_path.read_text(encoding="utf-8"))

        if not chunks:
            raise ValueError("Cannot index an empty chunk list.")

        existing_ids = self._collection.get(include=[])["ids"]
        if existing_ids:
            self._collection.delete(ids=existing_ids)

        texts = [c["text"] for c in chunks]
        vectors = self.encode(texts)
        self._collection.add(
            ids=[c["id"] for c in chunks],
            documents=texts,
            embeddings=vectors.tolist(),
            metadatas=[{"page": int(c["page"])} for c in chunks],
        )
        return len(chunks)

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        total = self._collection.count()
        if total == 0:
            return []

        q_vec = self.encode([query])
        results = self._collection.query(
            query_embeddings=q_vec.tolist(),
            n_results=min(top_k, total),
            include=["documents", "metadatas", "distances"],
        )

        hits = []
        for idx, chunk_id in enumerate(results["ids"][0]):
            hits.append(
                {
                    "id": chunk_id,
                    "text": results["documents"][0][idx],
                    "page": results["metadatas"][0][idx]["page"],
                    "distance": results["distances"][0][idx],
                }
            )
        return hits

