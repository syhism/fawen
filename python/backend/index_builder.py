import os
import sys
import logging
import argparse
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.config import (
    CORPUS_PATH,
    ENABLE_DENSE_RETRIEVER,
    FAISS_INDEX_PATH,
    EMBEDDINGS_CACHE_PATH,
)
from backend.knowledge_base import KnowledgeBase
from backend.retriever import BM25Retriever

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("fawen.index_builder")


def build_bm25_index(kb: KnowledgeBase, force: bool = False) -> BM25Retriever:
    logger.info("Building BM25 index...")
    bm25 = BM25Retriever(kb)
    bm25._build_index()
    logger.info("BM25 index built: %d terms, %d documents", len(bm25.idf), len(bm25.doc_chunks))
    return bm25


def build_dense_index(kb: KnowledgeBase, force: bool = False):
    if not ENABLE_DENSE_RETRIEVER:
        logger.info("Dense retriever disabled in config, skipping")
        return None

    if not force and os.path.exists(FAISS_INDEX_PATH):
        logger.info("FAISS index exists at %s, skipping (use --force to rebuild)", FAISS_INDEX_PATH)
        return None

    from backend.encoders import SentenceEncoder
    from backend.faiss_index import FAISSIndex
    from backend.retriever import build_dense_index as _build

    logger.info("Loading SentenceEncoder: BAAI/bge-small-zh-v1.5")
    encoder = SentenceEncoder()
    faiss_index = FAISSIndex()
    faiss_index = _build(kb, encoder, faiss_index, force_rebuild=force)

    import numpy as np
    if not os.path.exists(EMBEDDINGS_CACHE_PATH):
        logger.info("Encoding chunks for embedding cache...")
        embeddings, _ = encoder.encode_chunks(kb.chunks), None
        from backend.retriever import DenseRetriever
        emb, cids = DenseRetriever(kb, encoder, faiss_index).encode_chunks_for_build()
        np.save(EMBEDDINGS_CACHE_PATH, emb)
        del emb
        import gc
        gc.collect()

    logger.info("Dense index build complete: %d vectors", faiss_index.ntotal)
    return faiss_index


def main():
    parser = argparse.ArgumentParser(description="法问 FaWen 索引构建工具")
    parser.add_argument("--force", action="store_true", help="强制重建所有索引")
    parser.add_argument("--corpus", default=CORPUS_PATH, help="corpus.json 路径")
    parser.add_argument("--bm25-only", action="store_true", help="仅构建 BM25 索引")
    parser.add_argument("--dense-only", action="store_true", help="仅构建 Dense/FAISS 索引")
    args = parser.parse_args()

    logger.info("Loading knowledge base from %s", args.corpus)
    kb = KnowledgeBase(args.corpus)
    kb.load()
    logger.info("Knowledge base loaded: %d chunks", len(kb.chunks))

    if not args.dense_only:
        bm25 = build_bm25_index(kb, force=args.force)
        logger.info("BM25 index ready: %d tokens in vocabulary", len(bm25.idf))

    if not args.bm25_only:
        dense_index = build_dense_index(kb, force=args.force)
        if dense_index is not None:
            logger.info("Dense index ready: %d vectors", dense_index.ntotal)

    logger.info("All indices built successfully")


if __name__ == "__main__":
    main()
