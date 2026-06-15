import gc
import logging
import os
from typing import List

import numpy as np

from .config import EMBEDDING_MODEL, EMBEDDING_DIM, ENCODER_BATCH_SIZE
from .knowledge_base import LawChunk

logger = logging.getLogger("fawen.encoders")


class SentenceEncoder:
    def __init__(self, model_name: str = EMBEDDING_MODEL):
        self.model_name = model_name
        self.model = None
        self._loaded = False

    def _ensure_loaded(self):
        if self._loaded:
            return
        from sentence_transformers import SentenceTransformer

        logger.info("Loading SentenceEncoder model: %s", self.model_name)
        self.model = SentenceTransformer(self.model_name, device="cpu")
        self._loaded = True
        logger.info("SentenceEncoder model loaded")

    def encode(self, text: str) -> np.ndarray:
        self._ensure_loaded()
        assert self.model is not None
        emb = self.model.encode([text], batch_size=1, show_progress_bar=False,
                                normalize_embeddings=True)
        return emb[0].astype(np.float32)

    def encode_batch(self, texts: List[str], batch_size: int = ENCODER_BATCH_SIZE) -> np.ndarray:
        self._ensure_loaded()
        assert self.model is not None
        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=True,
            normalize_embeddings=True,
        )
        return embeddings.astype(np.float32)

    def encode_chunks(self, chunks: List[LawChunk]) -> np.ndarray:
        texts = [c.text for c in chunks]
        return self.encode_batch(texts)

    def release_memory(self):
        if self.model is not None:
            logger.info("Releasing SentenceEncoder model")
            del self.model
            self.model = None
            self._loaded = False
            gc.collect()

    @property
    def dim(self) -> int:
        return EMBEDDING_DIM
