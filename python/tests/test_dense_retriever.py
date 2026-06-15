import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.knowledge_base import KnowledgeBase
from backend.retriever import (
    BM25Retriever, TopicInferrer, SearchResult,
    DenseRetriever, HybridRetriever, _rrf_merge,
)
from backend.config import CORPUS_PATH


@pytest.fixture(scope="module")
def kb():
    k = KnowledgeBase(CORPUS_PATH)
    k.load()
    return k


@pytest.fixture(scope="module")
def bm25(kb):
    r = BM25Retriever(kb)
    r._build_index()
    return r


@pytest.fixture(scope="module")
def encoder():
    try:
        from backend.encoders import SentenceEncoder
        enc = SentenceEncoder()
        return enc
    except Exception:
        pytest.skip("SentenceEncoder model not available (download required)")


@pytest.fixture(scope="module")
def faiss_index(kb, encoder):
    from backend.faiss_index import FAISSIndex
    from backend.retriever import build_dense_index
    fi = FAISSIndex()
    try:
        return build_dense_index(kb, encoder, fi)
    except (OSError, ConnectionError, RuntimeError) as e:
        pytest.skip(f"Model download failed or index build error: {e}")


@pytest.fixture(scope="module")
def dense_retriever(kb, encoder, faiss_index):
    return DenseRetriever(kb, encoder, faiss_index)


@pytest.fixture(scope="module")
def hybrid_retriever(kb, bm25, dense_retriever):
    return HybridRetriever(kb, bm25, dense_retriever)


class TestDenseRetriever:
    def test_search_returns_results(self, dense_retriever):
        results = dense_retriever.search("\u517b\u72ac", top_k=5)
        assert len(results) > 0

    def test_search_results_have_chunks(self, dense_retriever):
        results = dense_retriever.search("\u73af\u5883\u4fdd\u62a4", top_k=3)
        for r in results:
            assert r.chunk is not None
            assert len(r.chunk.text) > 0

    def test_empty_query_returns_empty(self, dense_retriever):
        results = dense_retriever.search("")
        assert results == []

    def test_scores_in_range(self, dense_retriever):
        results = dense_retriever.search("\u4ea4\u901a\u7ba1\u7406", top_k=10)
        for r in results:
            assert -1.0 <= r.score <= 1.0

    def test_topic_filter_works(self, dense_retriever):
        results = dense_retriever.search("\u6c61\u67d3", top_k=5, topic_filter="\u73af\u5883\u4fdd\u62a4")
        for r in results:
            assert r.chunk.topic == "\u73af\u5883\u4fdd\u62a4"

    def test_top_k_respected(self, dense_retriever):
        for k in [1, 3, 10]:
            results = dense_retriever.search("\u7ba1\u7406", top_k=k)
            assert len(results) <= k


class TestHybridRetriever:
    def test_bm25_mode(self, hybrid_retriever):
        results = hybrid_retriever.search("\u517b\u72ac", top_k=5, mode="bm25")
        assert len(results) > 0

    def test_dense_mode(self, hybrid_retriever):
        results = hybrid_retriever.search("\u517b\u72ac", top_k=5, mode="dense")
        assert len(results) > 0

    def test_hybrid_mode(self, hybrid_retriever):
        results = hybrid_retriever.search("\u4ea4\u901a\u7ba1\u7406", top_k=5, mode="hybrid")
        assert len(results) > 0

    def test_hybrid_falls_back_when_no_dense(self, kb, bm25):
        ret = HybridRetriever(kb, bm25, None)
        results = ret.search("\u517b\u72ac", top_k=5, mode="hybrid")
        assert len(results) > 0

    def test_dense_falls_back_when_no_dense(self, kb, bm25):
        ret = HybridRetriever(kb, bm25, None)
        results = ret.search("\u517b\u72ac", top_k=5, mode="dense")
        assert len(results) > 0


class TestRRFMerge:
    def test_rrf_merge_basic(self, kb):
        chunks = kb.chunks[:5]
        bm25_results = [SearchResult(chunk=c, score=10.0, stem=c.stem) for c in chunks[:3]]
        dense_results = [SearchResult(chunk=c, score=1.0, stem=c.stem) for c in chunks[2:]]
        merged = _rrf_merge(bm25_results, dense_results, top_k=5)
        assert len(merged) <= 5
        assert len(merged) > 0

    def test_rrf_merge_empty(self):
        merged = _rrf_merge([], [], top_k=5)
        assert merged == []

    def test_rrf_merge_single_list(self, kb):
        c = kb.chunks[0]
        results = [SearchResult(chunk=c, score=10.0, stem=c.stem)]
        merged = _rrf_merge(results, [], top_k=5)
        assert len(merged) == 1


class TestEncoderLoadsWithoutError:
    def test_encoder_can_import(self):
        from backend.encoders import SentenceEncoder
        enc = SentenceEncoder()
        assert enc is not None
        assert enc.dim == 512
