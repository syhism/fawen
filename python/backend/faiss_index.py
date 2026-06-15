import gc
import logging
import os
from typing import List, Tuple

import numpy as np

from .config import EMBEDDING_DIM, FAISS_INDEX_PATH, EMBEDDINGS_CACHE_PATH

logger = logging.getLogger("fawen.faiss")


class FAISSIndex:
    def __init__(self, dim: int = EMBEDDING_DIM):
        self.dim = dim
        self.index = None
        self.chunk_ids: List[int] = []
        self._loaded = False

    def build(self, embeddings: np.ndarray, chunk_ids: List[int]):
        import faiss

        logger.info("Building FAISS index: %d vectors, dim=%d", len(embeddings), self.dim)
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        normalized = embeddings / norms

        self.index = faiss.IndexFlatIP(self.dim)
        self.index.add(normalized)
        self.chunk_ids = list(chunk_ids)
        self._loaded = True
        logger.info("FAISS index built: %d vectors", self.index.ntotal)

    def search(self, query_emb: np.ndarray, top_k: int) -> List[Tuple[int, float]]:
        if self.index is None or not self._loaded:
            raise RuntimeError("FAISS index not built or loaded")
        if query_emb.ndim == 1:
            query_emb = query_emb.reshape(1, -1)
        query_emb = query_emb.astype(np.float32)
        norms = np.linalg.norm(query_emb, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        query_emb = query_emb / norms

        top_k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(query_emb, top_k)

        results: List[Tuple[int, float]] = []
        for i in range(len(indices[0])):
            idx = int(indices[0][i])
            if idx < 0 or idx >= len(self.chunk_ids):
                continue
            results.append((self.chunk_ids[idx], float(scores[0][i])))
        return results

    def save(self, index_path: str = FAISS_INDEX_PATH,
              embeddings_path: str = EMBEDDINGS_CACHE_PATH):
        import faiss

        if self.index is None:
            raise RuntimeError("No index to save")
        os.makedirs(os.path.dirname(index_path), exist_ok=True)
        faiss.write_index(self.index, index_path)
        logger.info("FAISS index saved to %s", index_path)

    @classmethod
    def load(cls, index_path: str = FAISS_INDEX_PATH,
             chunk_ids: List[int] = None) -> "FAISSIndex":
        import faiss

        if not os.path.exists(index_path):
            raise FileNotFoundError(f"FAISS index not found at {index_path}")

        obj = cls()
        obj.index = faiss.read_index(index_path)
        obj.dim = obj.index.d
        obj.chunk_ids = list(chunk_ids) if chunk_ids else list(range(obj.index.ntotal))
        obj._loaded = True
        logger.info("FAISS index loaded from %s: %d vectors, dim=%d",
                     index_path, obj.index.ntotal, obj.dim)
        return obj

    @property
    def ntotal(self) -> int:
        if self.index is None:
            return 0
        return self.index.ntotal

    def release_memory(self):
        if self.index is not None:
            del self.index
            self.index = None
            self._loaded = False
            gc.collect()
